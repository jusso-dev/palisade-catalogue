"""Read an official CPython Windows setup and verify its embedded installer registrations."""
import argparse
import hashlib
import json
import re
import struct
import subprocess
import tempfile
import xml.etree.ElementTree as ET
from pathlib import Path


HERE = Path(__file__).resolve().parent
PUBLISHER = "Python Software Foundation"


def inspect(path, pal, anchors):
    record = json.loads(subprocess.check_output(
        [pal, "fileid", "inspect", "--json", "--tiers", "t0,t3,t5", "--anchor-dir", anchors, path]))
    signing = record["signing_state"]["value"]
    signer = signing.get("signer") or {}
    if signing["state"] != "trusted" or signer.get("publisher_name") != PUBLISHER:
        raise ValueError("expected a trusted Python Software Foundation signature")
    return record, signer


def extract(cabextract, archive, member):
    return subprocess.check_output([cabextract, "-p", "-F", member, archive])


def measure(setup, source, pal, anchors, cabextract):
    if setup.stat().st_size != source["size"] or source["size"] > 42 * 1024**2:
        raise ValueError("setup length differs from the pinned release")
    raw = setup.read_bytes()
    if hashlib.sha256(raw).hexdigest() != source["sha256"]:
        raise ValueError("setup SHA-256 differs")
    record, outer = inspect(setup, pal, anchors)
    if (record["content_sha256"] != source["sha256"] or outer["leaf"]["sha256_thumbprint"] != source["leaf_sha256"]
            or outer["root"]["sha256_thumbprint"] != source["root_sha256"]):
        raise ValueError("setup signing proof differs")
    with tempfile.TemporaryDirectory() as directory:
        folder = Path(directory)
        offset = raw.index(b"MSCF")
        length = struct.unpack_from("<I", raw, offset + 8)[0]
        if not 36 <= length <= len(raw) - offset:
            raise ValueError("invalid bootstrap cabinet extent")
        ux = folder / "bootstrap.cab"
        ux.write_bytes(raw[offset:offset + length])
        manifest = ET.fromstring(extract(cabextract, ux, "0"))
        container, = manifest.findall("{*}Container")
        size = int(container.attrib["FileSize"])
        if not 36 <= size <= len(raw) or container.get("Attached") != "yes":
            raise ValueError("invalid attached cabinet")
        candidates = []
        for marker in re.finditer(b"MSCF", raw):
            start = marker.start()
            if start + size <= len(raw) and struct.unpack_from("<I", raw, start + 8)[0] == size:
                data = raw[start:start+size]
                if hashlib.sha1(data).hexdigest() == container.attrib["Hash"].lower():
                    candidates.append(data)
        if len(candidates) != 1:
            raise ValueError("signed setup must identify exactly one payload cabinet")
        attached = folder / "components.cab"
        attached.write_bytes(candidates[0])
        payloads = {x.attrib["Id"]: x for x in manifest.findall("{*}Payload")}
        measurements = {}
        for package in manifest.findall(".//{*}MsiPackage"):
            package_id = package.attrib["Id"]
            payload = payloads[package_id].attrib
            if payload["Packaging"] != "embedded":
                continue
            if (payload.get("Container") != container.get("Id")
                    or not re.fullmatch(r"a[0-9]+", payload["SourcePath"])
                    or package_id not in {ref.get("Id") for ref in package.findall("{*}PayloadRef")}):
                raise ValueError("unbound MSI payload")
            data = extract(cabextract, attached, payload["SourcePath"])
            if len(data) != int(payload["FileSize"]) or hashlib.sha1(data).hexdigest() != payload["Hash"].lower():
                raise ValueError("MSI bytes differ from the signed bootstrap")
            digest = hashlib.sha256(data).hexdigest()
            if digest not in measurements:
                path = folder / "component.msi"
                path.write_bytes(data)
                rec, signer = inspect(path, pal, anchors)
                msi = rec["installer"]["value"]
                if not msi["signature_valid"] or rec["content_sha256"] != digest:
                    raise ValueError("unverified MSI database")
                measurements[digest] = {
                    "id": digest, "sha256": digest, "size": len(data), "kind": "signed_installer",
                    "manufacturer": msi["manufacturer"], "installer_product": msi["product_name"],
                    "version": msi["product_version"], "product_code": msi["product_code"].upper(),
                    "upgrade_code": msi["upgrade_code"].upper(), "signer_cn": signer["publisher_name"],
                    "root_sha256": signer["root"]["sha256_thumbprint"], "leaf_sha256": signer["leaf"]["sha256_thumbprint"],
                    "leaf_tbs_sha256": signer["leaf"]["tbs_hash_sha256"],
                    "signer_dn_sha256": hashlib.sha256(signer["publisher_dn"].encode()).hexdigest(),
                    "packages": [],
                }
            row = measurements[digest]
            provided, = package.findall("{*}Provides")
            if (row["product_code"] != package.get("ProductCode") or row["version"] != package.get("Version")
                    or row["installer_product"] != provided.get("DisplayName")
                    or row["upgrade_code"] not in {x.get("Id") for x in package.findall("{*}RelatedPackage")}
                    or row["manufacturer"] != PUBLISHER):
                raise ValueError("separately signed setup and MSI disagree on registration")
            row["packages"].append(package_id)
        return measurements


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("setup", type=Path)
    parser.add_argument("--pal", default="pal")
    parser.add_argument("--anchors", required=True)
    parser.add_argument("--cabextract", default="cabextract")
    args = parser.parse_args()
    with args.setup.open("rb") as stream:
        sha = hashlib.file_digest(stream, "sha256").hexdigest()
    source = json.loads((HERE / "sources.json").read_bytes())["bundles"][sha]
    observed = measure(args.setup.resolve(), source, args.pal, args.anchors, args.cabextract)
    count = 0
    for line in (HERE / "installers.jsonl").read_text().splitlines():
        entry = json.loads(line)
        if sha not in entry["bundles"]:
            continue
        row = observed[entry["sha256"]].copy()
        if sorted(row.pop("packages")) != entry["bundles"][sha] or any(entry[k] != v for k, v in row.items()):
            raise ValueError("recorded MSI facts differ from the signed vendor release")
        count += 1
    if count != source["retained"]:
        raise ValueError("missing referenced MSIs")
    print(f"{source['release']} {source['arch']}: {count} independently signed registration records verified")
