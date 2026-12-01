"""Check recorded SDK registration references against a Microsoft-signed setup file."""
import argparse
import hashlib
import json
import struct
import subprocess
import xml.etree.ElementTree as ET
from pathlib import Path


ROOT_SHA256 = "df545bf919a2439c36983b54cdfc903dfa4f37d3996d8d84b4c31eec6f3c163e"


def registrations(raw):
    # The four pinned WiX Burn setup files put their manifest in cabinet member 0.
    offset = raw.index(b"MSCF")
    length = struct.unpack_from("<I", raw, offset + 8)[0]
    if length < 36 or offset + length > len(raw):
        raise ValueError("invalid Burn cabinet extent")
    manifest = subprocess.check_output(
        ["bsdtar", "-xOf", "-", "0"], input=raw[offset:offset + length]
    )
    root = ET.fromstring(manifest)
    payloads = {node.attrib["Id"]: node for node in root.findall("{*}Payload")}
    result = {}
    for node in root.findall(".//{*}MsiPackage"):
        package = node.attrib["Id"]
        payload = payloads[package].attrib
        if package in result or package not in {ref.get("Id") for ref in node.findall("{*}PayloadRef")}:
            raise ValueError("ambiguous bundle payload")
        codes = {entry.attrib["Id"].upper() for entry in node.findall("{*}RelatedPackage")}
        if len(codes) != 1:
            raise ValueError("ambiguous bundle upgrade family")
        result[package] = {
            "product_code": node.attrib["ProductCode"].upper(),
            "upgrade_code": codes.pop(),
            "version": node.attrib["Version"],
            "filename": payload["FilePath"].replace("\\", "/"),
            "payload_sha1": payload["Hash"].lower(),
            "size": int(payload["FileSize"]),
        }
    return result


def verify(root, setup, pal, anchors):
    if setup.stat().st_size > 4 * 1024 * 1024:
        raise ValueError("setup exceeds cohort size limit")
    raw = setup.read_bytes()
    digest = hashlib.sha256(raw).hexdigest()
    sources = json.loads((root / "sources.json").read_bytes())["bundles"]
    bundle = sources[digest]
    if len(raw) != bundle["size"]:
        raise ValueError("setup length differs")
    cmd = [pal, "fileid", "inspect", "--json", "--tiers", "t0,t3,t5",
           "--anchor-dir", str(anchors), str(setup.resolve())]
    record = json.loads(subprocess.check_output(cmd))
    signing = record["signing_state"]["value"]
    signer = signing.get("signer") or {}
    if (record["content_sha256"] != digest or signing["state"] != "trusted"
            or signer.get("publisher_name") != "Microsoft Corporation"
            or signer.get("root", {}).get("sha256_thumbprint") != ROOT_SHA256):
        raise ValueError("untrusted SDK bootstrapper")
    actual = registrations(raw)
    count = 0
    for line in (root / "installers.jsonl").read_text().splitlines():
        row = json.loads(line)
        if row["bundle_sha256"] != digest:
            continue
        expected = actual[row["bundle_package"]]
        if any(row[field] != value for field, value in expected.items()):
            raise ValueError(f"{row['catalogue_id']}: signed bundle reference differs")
        count += 1
    if count != bundle["retained_files"]:
        raise ValueError("bundle evidence count differs")
    print(f"{bundle['package']}: {count} signed registration references verified")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("setup", type=Path)
    parser.add_argument("--pal", default="pal")
    parser.add_argument("--anchors", type=Path, required=True)
    args = parser.parse_args()
    verify(Path(__file__).resolve().parent, args.setup, args.pal, args.anchors)
