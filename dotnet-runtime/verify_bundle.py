"""Verify Microsoft .NET runtime setup bytes and audit each embedded MSI without installation."""
import argparse
import hashlib
import json
import re
import struct
import subprocess
import tempfile
import xml.etree.ElementTree as ET
from pathlib import Path


ROOT = "847df6a78497943f27fc72eb93f9a637320a02b561d0a91b09e87a7807ed7c61"
HERE = Path(__file__).resolve().parent


def inspect(path, pal, anchors):
    record = json.loads(subprocess.check_output(
        [pal, "fileid", "inspect", "--json", "--tiers", "t0,t3,t5", "--anchor-dir", anchors, path]))
    signing = record["signing_state"]["value"]
    signer = signing.get("signer") or {}
    if (signing["state"] != "trusted" or signer.get("publisher_name") != ".NET"
            or signer.get("leaf", {}).get("subject_o") != "Microsoft Corporation"
            or signer.get("root", {}).get("sha256_thumbprint") != ROOT):
        raise ValueError("expected verified Microsoft .NET release signer")
    return record, signer


def cabinet(raw, offset):
    size = struct.unpack_from("<I", raw, offset + 8)[0]
    if not 36 <= size <= len(raw) - offset:
        raise ValueError("invalid CAB extent")
    return raw[offset:offset + size]


def measure(setup, source, pal, anchors, cabextract):
    if setup.stat().st_size > 32 * 1024**2:
        raise ValueError("setup exceeds survey bound")
    raw = setup.read_bytes()
    if len(raw) != source["size"] or hashlib.sha512(raw).hexdigest() != source["sha512"]:
        raise ValueError("setup differs from pinned .NET release metadata")
    record, _ = inspect(setup, pal, anchors)
    if record["content_sha256"] != source["sha256"]:
        raise ValueError("setup SHA-256 differs")
    with tempfile.TemporaryDirectory() as directory:
        temp = Path(directory)
        ux = temp / "ux.cab"
        ux.write_bytes(cabinet(raw, raw.index(b"MSCF")))
        manifest = ET.fromstring(subprocess.check_output([cabextract, "-p", "-F", "0", ux]))
        container, = manifest.findall("{*}Container")
        length = int(container.attrib["FileSize"])
        matches = []
        for marker in re.finditer(b"MSCF", raw):
            offset = marker.start()
            if offset + 12 <= len(raw) and struct.unpack_from("<I", raw, offset + 8)[0] == length:
                candidate = cabinet(raw, offset)
                if hashlib.sha512(candidate).hexdigest() == container.attrib["Hash"].lower():
                    matches.append(candidate)
        if len(matches) != 1:
            raise ValueError("expected one authenticated payload cabinet")
        attached = temp / "attached.cab"
        attached.write_bytes(matches[0])
        payloads = {node.attrib["Id"]: node for node in manifest.findall("{*}Payload")}
        rows = []
        for package in manifest.findall(".//{*}MsiPackage"):
            name = package.attrib["Id"]
            payload = payloads[name].attrib
            reference, = package.findall("{*}PayloadRef")
            if (reference.get("Id") != name or payload["Container"] != container.get("Id")
                    or not re.fullmatch("a[0-9]+", payload["SourcePath"])):
                raise ValueError("unexpected MSI payload reference")
            data = subprocess.check_output([cabextract, "-p", "-F", payload["SourcePath"], attached])
            if len(data) != int(payload["FileSize"]) or hashlib.sha512(data).hexdigest() != payload["Hash"].lower():
                raise ValueError("MSI differs from signed setup manifest")
            path = temp / "payload.msi"
            path.write_bytes(data)
            record, signer = inspect(path, pal, anchors)
            msi = record["installer"]["value"]
            provides, = package.findall("{*}Provides")
            if (not msi["signature_valid"] or msi["product_code"].upper() != package.get("ProductCode")
                    or msi["upgrade_code"].upper() != package.get("UpgradeCode")
                    or msi["product_version"] != package.get("Version")
                    or msi["product_name"] != provides.get("DisplayName")):
                raise ValueError("signed setup and MSI registration properties differ")
            digest = hashlib.sha256(data).hexdigest()
            if record["content_sha256"] != digest:
                raise ValueError("MSI SHA-256 differs from inspector")
            code = msi["upgrade_code"].upper()
            rows.append({
                "catalogue_id": "com.microsoft.dotnet.msi-" + code.strip("{}").lower(),
                "id": digest, "sha256": digest, "size": len(data), "url": source["url"],
                "bundle_sha256": source["sha256"], "bundle_package": name, "rid": source["rid"],
                "kind": "signed_installer", "signer_cn": signer["publisher_name"],
                "signer_dn_sha256": hashlib.sha256(signer["publisher_dn"].encode()).hexdigest(),
                "leaf_sha256": signer["leaf"]["sha256_thumbprint"],
                "leaf_tbs_sha256": signer["leaf"]["tbs_hash_sha256"], "root_sha256": ROOT,
                "manufacturer": msi["manufacturer"], "installer_product": msi["product_name"],
                "product_code": msi["product_code"].upper(), "upgrade_code": code, "version": msi["product_version"],
            })
    return sorted(rows, key=lambda row: row["catalogue_id"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("setup", type=Path)
    parser.add_argument("--pal", default="pal")
    parser.add_argument("--anchors", required=True)
    parser.add_argument("--cabextract", default="cabextract")
    args = parser.parse_args()
    sources = json.loads((HERE / "sources.json").read_bytes())
    with args.setup.open("rb") as stream:
        digest = hashlib.file_digest(stream, "sha256").hexdigest()
    source, = [b for b in sources["bundles"] if b["sha256"] == digest]
    actual = measure(args.setup.resolve(), source, args.pal, args.anchors, args.cabextract)
    rows = [json.loads(line) for line in (HERE / "installers.jsonl").read_text().splitlines()]
    expected = [row for row in rows if row["bundle_sha256"] == digest]
    if actual != expected:
        raise ValueError("MSI evidence differs from the recorded survey")
    print(f"{source['rid']}: {len(actual)} embedded installer identities verified")
