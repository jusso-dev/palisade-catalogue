"""Extend an independent reference ledger using pinned WinGet ARP metadata."""

import argparse
import json
import re
from collections import defaultdict
from pathlib import Path


def norm(value):
    return str(value or "").strip().casefold()


def write(path, value):
    path.write_text(
        json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )


def add_labels(captures, evidence, folders, prepared):
    entries = {
        r["id"]: r["catalogue_id"]
        for line in evidence.read_text(encoding="utf-8").splitlines()
        if (r := json.loads(line))
    }
    refs = {}
    for folder in folders:
        for file in folder.glob("*.json"):
            r = json.loads(file.read_text(encoding="utf-8"))
            refs[r["installer_sha256"]] = r
    by_code, by_fields = defaultdict(list), defaultdict(list)
    for r in refs.values():
        for fact in r["exact_arp_facts"]:
            code = norm(fact.get("ProductCode"))
            if code:
                by_code[code].append(
                    (r, "pinned installer manifest ProductCode", r["installer_url"])
                )
            triple = tuple(
                norm(fact.get(k))
                for k in ("DisplayName", "Publisher", "DisplayVersion")
            )
            if all(triple):
                by_fields[triple].append(
                    (
                        r,
                        "pinned AppsAndFeatures DisplayName, Publisher and DisplayVersion",
                        r["installer_url"],
                    )
                )
        locale_key = (
            norm(r.get("package_name")),
            norm(r.get("publisher")),
            norm(r.get("version")),
        )
        if all(locale_key) and r.get("locale_url"):
            by_fields[locale_key].append(
                (
                    r,
                    "pinned WinGet package name, publisher and version",
                    r["locale_url"],
                )
            )
    raw = {}
    for cap in captures:
        for line in cap.read_text(encoding="utf-8-sig").splitlines():
            r = json.loads(line)
            if r["type"] == "observation":
                raw[r["device"], r["installation"]] = r
    existing = {
        (l["device"], l["application"]): l
        for l in json.loads((prepared / "labels.json").read_text(encoding="utf-8"))
    }
    audit = []
    for l in json.loads((prepared / "reference-ledger.json").read_text(encoding="utf-8")):
        key = (l["device"], l["application"])
        r = raw[key]
        if r["source"] != "uninstall_registry":
            continue
        code = norm(r.get("product_code"))
        triple = tuple(
            norm(r.get(k))
            for k in ("display_name", "declared_publisher", "display_version")
        )
        hits = by_code[code] + by_fields[triple]
        ids = set(l["winget_candidates"]) | {m[0]["id"] for m in hits}
        if len(ids) != 1:
            if hits:
                existing.pop(key, None)
            continue
        id_ = next(iter(ids))
        if id_ not in entries or not hits:
            continue
        best = next((m for m in hits if m[1].endswith("ProductCode")), hits[0])
        ref, basis, url = best
        info = {
            "device": key[0],
            "application": key[1],
            "entry": entries[id_],
            "source": basis + " for " + id_ + " at " + url,
        }
        existing.setdefault(key, info)
        audit.append(
            {
                **info,
                "display_name": r.get("display_name"),
                "declared_publisher": r.get("declared_publisher"),
                "display_version": r.get("display_version"),
                "product_code": r.get("product_code"),
                "manifest_sha256": ref["installer_sha256"],
                "locale_sha256": ref.get("locale_sha256"),
            }
        )
    write(prepared / "labels-extended.json", [existing[k] for k in sorted(existing)])
    write(prepared / "arp-reference-ledger.json", audit)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--evidence", type=Path, required=True)
    ap.add_argument("--references", type=Path, action="append", required=True)
    ap.add_argument("--prepared", type=Path, required=True)
    ap.add_argument("capture", type=Path, nargs="+")
    args = ap.parse_args()
    add_labels(args.capture, args.evidence, args.references, args.prepared)
