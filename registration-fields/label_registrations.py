"""Check registered application facts against the signed properties of vendor release files."""
import argparse
import gzip
import json
from collections import defaultdict
from pathlib import Path


def read(path):
    return gzip.open(path, "rt", encoding="utf-8-sig") if path.suffix == ".gz" else path.open(encoding="utf-8-sig")


def normalized(text):
    return (text or "").strip().casefold()


def references(root):
    measured = json.loads((root / "registration-fields/manufacturers.json").read_bytes())
    manufacturers = {}
    for manufacturer, digests in measured.items():
        if not manufacturer.strip():
            raise ValueError("empty measured manufacturer")
        for digest in digests:
            if digest in manufacturers:
                raise ValueError("duplicate MSI manufacturer evidence")
            manufacturers[digest] = manufacturer
    by_registration = defaultdict(list)
    for directory, limit in [("windows-sdk", 4 * 1024**2), ("visual-studio", 1024**2)]:
        for line in (root / directory / "installers.jsonl").read_text().splitlines():
            row = json.loads(line)
            if row["sha256"] not in manufacturers:
                continue
            if row["size"] > limit:
                raise ValueError("MSI exceeds the recorded survey limit")
            manufacturer = manufacturers.pop(row["sha256"])
            key = (normalized(row["product_code"]), row["version"],
                   normalized(row["installer_product"]), normalized(manufacturer))
            by_registration[key].append(row)
    if manufacturers:
        raise ValueError("manufacturer evidence outside the frozen cohort")
    for line in (root / "dotnet-runtime/installers.jsonl").read_text().splitlines():
        row = json.loads(line)
        key = (normalized(row["product_code"]), row["version"],
               normalized(row["installer_product"]), normalized(row["manufacturer"]))
        by_registration[key].append(row)
    return by_registration


def label(capture, previous, refs):
    result = {(row["device"], row["application"]): row for row in previous}
    for row in capture:
        if row.get("source") != "uninstall_registry" or not row.get("windows_installer"):
            continue
        key = (normalized(row.get("product_code")), row.get("display_version"),
               normalized(row.get("display_name")), normalized(row.get("declared_publisher")))
        candidates = refs.get(key, [])
        if len({entry["catalogue_id"] for entry in candidates}) != 1:
            continue
        release = min(candidates, key=lambda item: item["sha256"])
        observation = row["device"], row["installation"]
        item = {"device": observation[0], "application": observation[1], "entry": release["catalogue_id"],
                "source": f"Registered ProductCode, version, product name and Manufacturer equal signed MSI "
                          f"properties of {release['sha256']} distributed at {release['url']}"}
        if observation in result and result[observation]["entry"] != item["entry"]:
            raise ValueError(f"conflicting signed vendor registration evidence for {observation}")
        result.setdefault(observation, item)
    return [result[k] for k in sorted(result)]


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("capture", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--labels", type=Path)
    args = parser.parse_args()
    previous = []
    if args.labels:
        with read(args.labels) as stream:
            previous = json.load(stream)
    with read(args.capture) as stream:
        labels = label((json.loads(line) for line in stream), previous, references(Path(__file__).resolve().parents[1]))
    args.output.write_text(json.dumps(labels, ensure_ascii=False, indent=2) + "\n")
