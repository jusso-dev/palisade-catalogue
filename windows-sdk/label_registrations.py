"""Label Windows Installer registrations using the separately signed SDK setup manifests."""
import argparse
import gzip
import json
from collections import defaultdict
from pathlib import Path


def read(path):
    return gzip.open(path, "rt", encoding="utf-8-sig") if path.suffix == ".gz" else path.open(encoding="utf-8-sig")


def labels(capture, existing, directory):
    sources = json.loads((directory / "sources.json").read_bytes())["bundles"]
    references = defaultdict(list)
    for line in (directory / "installers.jsonl").read_text().splitlines():
        row = json.loads(line)
        references[(row["product_code"], row["version"])].append(row)
    result = {(row["device"], row["application"]): row for row in existing}
    for row in capture:
        if (row.get("source") != "uninstall_registry" or not row.get("windows_installer")
                or (row.get("declared_publisher") or "").strip().casefold() != "microsoft corporation"):
            continue
        evidence = references.get(((row.get("product_code") or "").upper(), row.get("display_version")), [])
        if len({item["catalogue_id"] for item in evidence}) != 1:
            continue
        ref = min(evidence, key=lambda item: item["bundle_sha256"])
        key = row["device"], row["installation"]
        record = {"device": key[0], "application": key[1], "entry": ref["catalogue_id"],
                  "source": f"Microsoft ARP ProductCode and version match package {ref['bundle_package']} "
                            f"in signed SDK setup {sources[ref['bundle_sha256']]['url']}"}
        if key in result and result[key]["entry"] != record["entry"]:
            raise ValueError(f"conflicting registration sources for {key}")
        result.setdefault(key, record)
    return [result[key] for key in sorted(result)]


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("capture", type=Path, help="Native observation JSON Lines, optionally gzipped")
    parser.add_argument("output", type=Path)
    parser.add_argument("--labels", type=Path, help="Existing independent registration labels")
    args = parser.parse_args()
    existing = []
    if args.labels:
        with read(args.labels) as stream:
            existing = json.load(stream)
    with read(args.capture) as stream:
        result = labels((json.loads(line) for line in stream), existing, Path(__file__).resolve().parent)
    args.output.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n")
