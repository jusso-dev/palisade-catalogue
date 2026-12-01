"""Derive exact registration labels and optionally corroborate older, byte-identical MSI observations."""
import argparse
import gzip
import json
from collections import defaultdict
from pathlib import Path


HERE = Path(__file__).resolve().parent


def read(path):
    return gzip.open(path, "rt", encoding="utf-8-sig") if path.suffix == ".gz" else path.open(encoding="utf-8-sig")


def normalized(value):
    return (value or "").strip().casefold()


def run(observations, inventory, existing):
    entries = [json.loads(line) for line in (HERE / "installers.jsonl").read_text().splitlines()]
    by_product = defaultdict(list)
    for row in entries:
        key = (row["product_code"], row["version"], normalized(row["installer_product"]), normalized(row["manufacturer"]))
        by_product[key].append(row)
    labels = {(row["device"], row["application"]): row for row in existing}
    for registration in observations:
        if registration.get("source") != "uninstall_registry" or not registration.get("windows_installer"):
            continue
        identity = ((registration.get("product_code") or "").upper(), registration.get("display_version"),
                    normalized(registration.get("display_name")), normalized(registration.get("declared_publisher")))
        evidence = by_product.get(identity, [])
        if len({r["catalogue_id"] for r in evidence}) != 1:
            continue
        source = min(evidence, key=lambda r: r["sha256"])
        key = registration["device"], registration["installation"]
        if key in labels and labels[key]["entry"] != source["catalogue_id"]:
            raise ValueError("existing independent registration reference disagrees with PSF release")
        labels.setdefault(key, {"device": key[0], "application": key[1], "entry": source["catalogue_id"],
                                "source": f"Exact ARP ProductCode, version, title and Manufacturer from "
                                          f"separately signed PSF setup {source['url']} and MSI {source['sha256']}"})
    witnessed = corroborate(inventory, entries)
    return [labels[key] for key in sorted(labels)], witnessed


def corroborate(inventory, releases):
    """Fill an absent MSI signature bit only for observed bytes matching every signed identity field."""
    by_bytes = {entry["sha256"]: entry for entry in releases}
    witnessed = 0
    for observation in inventory:
        for file in observation["files"]:
            release = by_bytes.get(file.get("content_sha256"))
            item = file.get("installer") or {}
            if release is None or item.get("status") != "computed":
                continue
            msi = item["value"]
            if "signature_valid" in msi:
                continue
            signing = file.get("signing_state") or {}
            state = signing.get("value") or {}
            signer = state.get("signer") or {}
            if (signing.get("status") != "computed" or state.get("state") != "trusted"
                    or signer.get("publisher_name") != release["signer_cn"]
                    or (signer.get("leaf") or {}).get("tbs_hash_sha256") != release["leaf_tbs_sha256"]
                    or (msi.get("product_code") or "").upper() != release["product_code"]
                    or (msi.get("upgrade_code") or "").upper() != release["upgrade_code"]
                    or msi.get("product_name") != release["installer_product"]
                    or msi.get("product_version") != release["version"]):
                raise ValueError("byte-identical MSI disagrees with captured identity fields")
            msi["signature_valid"] = True
            witnessed += 1
    return witnessed


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("capture", type=Path)
    parser.add_argument("inventory", type=Path)
    parser.add_argument("previous_labels", type=Path)
    parser.add_argument("output", type=Path, help="new directory for derived inventory and labels")
    args = parser.parse_args()
    with read(args.inventory) as stream:
        inventory = json.load(stream)
    with read(args.previous_labels) as stream:
        previous = json.load(stream)
    with read(args.capture) as stream:
        labels, witnessed = run((json.loads(line) for line in stream), inventory, previous)
    args.output.mkdir(exist_ok=False, parents=True)
    for name, data in [("labels", labels), ("inventory", inventory)]:
        (args.output / (name + ".json")).write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n")
    print(f"{len(inventory)} original registrations, {len(labels)} labels, {witnessed} missing MSI signature flags corroborated by exact file bytes")
