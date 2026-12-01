"""Replay one recorded vendor file using the Palisade file identity inspector."""
import argparse
import hashlib
import json
import subprocess
from pathlib import Path


def verify(evidence, package_id, path, pal, anchors, manufacturers=None):
    candidates = [r for line in evidence.read_text(encoding="utf-8").splitlines()
                  if (r := json.loads(line))["id"] == package_id]
    if len(candidates) != 1:
        raise ValueError(f"expected exactly one evidence row for {package_id}")
    row = candidates[0]
    with path.open("rb") as stream:
        digest = hashlib.file_digest(stream, "sha256").hexdigest()
    if digest != row["sha256"]:
        raise ValueError("file does not match the recorded release digest")
    if "payload_sha1" in row:
        with path.open("rb") as stream:
            if hashlib.file_digest(stream, "sha1").hexdigest() != row["payload_sha1"]:
                raise ValueError("file differs from the payload in the signed SDK bootstrapper")
    run = subprocess.run([pal, "fileid", "inspect", "--json", "--tiers", "t0,t1,t2,t3,t5",
                          "--anchor-dir", str(anchors), str(path.resolve())],
                         capture_output=True, text=True, check=True)
    record = json.loads(run.stdout)
    signing = record["signing_state"]["value"]
    signer = signing.get("signer") or {}
    if record["content_sha256"] != digest or signing["state"] != "trusted":
        raise ValueError("Palisade did not verify the expected file and signature")
    check = {"signer_cn": signer["publisher_name"], "signer_dn_sha256": hashlib.sha256(signer["publisher_dn"].encode("utf-8")).hexdigest(),
             "leaf_tbs_sha256": signer["leaf"]["tbs_hash_sha256"],
             "leaf_sha256": signer["leaf"]["sha256_thumbprint"],
             "root_sha256": signer["root"]["sha256_thumbprint"]}
    if row["kind"] == "signed_installer":
        msi = record["installer"]["value"]
        if not msi["signature_valid"]:
            raise ValueError("installer signature did not validate")
        check.update(upgrade_code=msi["upgrade_code"], product_code=msi["product_code"])
        if "discovery_package" in row or "bundle_package" in row:
            check.update(installer_product=msi["product_name"], version=msi["product_version"])
        if "manufacturer" in row:
            check["manufacturer"] = msi.get("manufacturer")
        if manufacturers is not None:
            recorded = json.loads(manufacturers.read_bytes())
            names = [name for name, hashes in recorded.items() if digest in hashes]
            if names != [msi.get("manufacturer")]:
                raise ValueError("MSI Manufacturer differs from the independent registration evidence")
    elif row["kind"] == "signed_package":
        package = record["package"]["value"]
        if not package["signature_valid"]:
            raise ValueError("package signature did not validate")
        check["pfn"] = package["pfn"]
    elif row["kind"] == "signed_executable":
        version = record["pe"]["value"]["version"]
        check["product_name"] = version["product_name"]
        if "pe_product_version" in row:
            check["pe_product_version"] = version["product_version"]
    else:
        raise ValueError("unsupported evidence kind")
    for key, observed in check.items():
        if observed != row[key]:
            raise ValueError(f"{key} differs from the recorded evidence")
    print(f"Verified {row['catalogue_id']} {digest}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("package_id", help="WinGet ID, or the release SHA-256 for a Microsoft component ledger")
    parser.add_argument("file", type=Path)
    parser.add_argument("--evidence", type=Path, default=Path(__file__).with_name("evidence.jsonl"))
    parser.add_argument("--pal", default="pal")
    parser.add_argument("--anchors", type=Path, required=True)
    parser.add_argument("--manufacturers", type=Path, help="Check the signed MSI Manufacturer against this evidence")
    args = parser.parse_args()
    verify(args.evidence, args.package_id, args.file, args.pal, args.anchors, args.manufacturers)
