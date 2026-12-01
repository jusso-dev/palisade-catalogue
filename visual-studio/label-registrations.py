"""Label native Windows ARP records using independent signed Microsoft releases."""
import argparse
import json
from collections import defaultdict
from pathlib import Path


def normalized(value):
    return (value or "").strip().casefold()


def label(capture, releases, existing):
    by_code = defaultdict(list)
    by_title_version = defaultdict(list)
    for release in releases:
        by_code[normalized(release["product_code"])].append(release)
        by_title_version[(normalized(release["installer_product"]), release["version"])].append(release)
    labels = {(row["device"], row["application"]): row for row in existing}
    for row in capture:
        if row.get("source") != "uninstall_registry" or not row.get("windows_installer"):
            continue
        publisher = normalized(row.get("declared_publisher"))
        title = normalized(row.get("display_name"))
        if publisher != "microsoft corporation" or not title:
            continue
        code = normalized(row.get("product_code"))
        if code in by_code:
            candidates = [r for r in by_code[code] if normalized(r["installer_product"]) == title]
            method = "registered MSI ProductCode, ARP title and publisher"
        else:
            candidates = by_title_version[(title, row.get("display_version"))]
            method = "ARP exact title, version and publisher"
        if len({r["catalogue_id"] for r in candidates}) != 1:
            continue
        source = min(candidates, key=lambda r: r["sha256"])
        key = row["device"], row["installation"]
        record = {"device": key[0], "application": key[1], "entry": source["catalogue_id"],
                  "source": f"{method} corroborated by signed Microsoft release {source['url']}"}
        if key in labels and labels[key]["entry"] != record["entry"]:
            raise ValueError(f"independent reference sources disagree on {key}")
        labels.setdefault(key, record)
    return [labels[key] for key in sorted(labels)]


def json_lines(path):
    with path.open(encoding="utf-8-sig") as stream:
        for line in stream:
            yield json.loads(line)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("capture", type=Path, help="Native collector JSON Lines output")
    parser.add_argument("output", type=Path, help="Combined evaluator reference labels")
    parser.add_argument("--releases", type=Path, default=Path(__file__).with_name("installers.jsonl"))
    parser.add_argument("--labels", type=Path, help="Optional independent reference labels")
    args = parser.parse_args()
    existing = json.loads(args.labels.read_text(encoding="utf-8")) if args.labels else []
    labels = label(json_lines(args.capture), json_lines(args.releases), existing)
    args.output.write_text(json.dumps(labels, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
