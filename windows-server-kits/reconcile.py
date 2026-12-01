"""Reconcile all independently signed release measurements with the preceding catalogue."""
import argparse
import json
import runpy
import tempfile
from collections import Counter, defaultdict
from pathlib import Path


HERE = Path(__file__).resolve().parent
PILOT = runpy.run_path(str(HERE.parent / "cpython-windows/retrospective/verify.py"))
BASELINE = "5bcd63b65b87b5a9d88231363a5199f0e8eb0ccbdacd708b04c3d55478e4c4b6"


def known_ids(measured, rows, baseline, evaluator):
    with tempfile.TemporaryDirectory() as temporary:
        folder = Path(temporary)
        cat = PILOT["compiled"](evaluator, baseline, folder / "catalogue.json", BASELINE)
        labels = folder / "labels.json"
        labels.write_text("[]")
        known = {}
        ids = sorted(rows)
        for start in range(0, len(ids), 100):
            group = ids[start:start + 100]
            batch = [{"device": "signed-release", "application": digest,
                      "files": [json.loads((measured / "identities" / (digest + ".json")).read_bytes())]} for digest in group]
            inventory = folder / "batch.json"
            inventory.write_text(json.dumps(batch))
            outcome = json.loads(PILOT["score"](evaluator, cat, inventory, labels))
            if outcome["ambiguous"] or outcome["matched"] != len(outcome["sample"]):
                raise ValueError("ambiguous or incomplete prior matches on original vendor files")
            known.update({r["application"]: r["matched_entry"] for r in outcome["sample"]})
        return known


def reconcile(measured, baseline, evaluator):
    rows = [json.loads(f.read_bytes()) for f in sorted(measured.glob("[0-9][0-9][0-9][0-9].json"))]
    if len(rows) != 323:
        raise ValueError("incomplete signed SDK/WDK package chain")
    verified = defaultdict(list)
    rejected = []
    for row in rows:
        if "excluded" in row:
            rejected.append({k: row[k] for k in ("bundle_sha256", "bundle_package", "excluded")})
        else:
            verified[row["sha256"]].append(row)
    existing = known_ids(measured, verified, baseline, evaluator)
    by_family = defaultdict(list)
    for digest, records in sorted(verified.items()):
        by_family[records[0]["signer_cn"], records[0]["upgrade_code"]].append(digest)
    new, prior = [], []
    for (_, code), digests in sorted(by_family.items()):
        previous_ids = {existing[digest] for digest in digests if digest in existing}
        names = {r["installer_product"].strip().casefold() for digest in digests for r in verified[digest]}
        for digest in digests:
            records = sorted(verified[digest], key=lambda r: (r["bundle_sha256"], r["bundle_package"]))
            row = dict(records[0])
            if len(previous_ids) > 1 or (previous_ids and digest not in existing) or (not previous_ids and len(names) != 1):
                for release in records:
                    rejected.append({"bundle_sha256": release["bundle_sha256"], "bundle_package": release["bundle_package"],
                                     "excluded": "upgrade family has competing titles or existing identity scopes"})
                continue
            row["catalogue_id"] = existing[digest] if previous_ids else "com.microsoft.windowskit.msi-" + code.strip("{}").lower()
            row["memberships"] = [{k: r[k] for k in ("bundle_sha256", "bundle_package", "url")} for r in records]
            (prior if previous_ids else new).append(row)
    counts = {"individual_package_references": len(rows),
              "eligible_bytes": sum(r["size"] for r in rows if r["size"] <= 4 * 1024**2),
              "eligible_references": sum(r["size"] <= 4 * 1024**2 for r in rows),
              "signed_distinct_files": len(verified), "signed_measurements": sum(map(len, verified.values())),
              "new_files": len(new), "new_identities": len({r["catalogue_id"] for r in new}),
              "existing_files": len(prior), "existing_identities": len({r["catalogue_id"] for r in prior}),
              "excluded_references": dict(Counter(r["excluded"] for r in rejected))}
    return {"installers.jsonl": new, "existing-identities.jsonl": prior,
            "exclusions.jsonl": rejected, "survey-totals.json": counts}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("measurements", type=Path)
    parser.add_argument("baseline", type=Path)
    parser.add_argument("evaluator", type=Path)
    parser.add_argument("--record", type=Path, help="write results to a new directory")
    args = parser.parse_args()
    if args.record:
        args.record.mkdir(exist_ok=False, parents=True)
    result = reconcile(args.measurements, args.baseline, args.evaluator)
    for filename, rows in result.items():
        if isinstance(rows, list):
            text = "".join(json.dumps(row, sort_keys=True) + "\n" for row in sorted(rows, key=lambda r: (r.get("sha256", ""), r["bundle_sha256"], r["bundle_package"])))
        else:
            text = json.dumps(rows, sort_keys=True, indent=2) + "\n"
        if args.record:
            (args.record / filename).write_text(text)
        elif (HERE / filename).read_text() != text:
            raise ValueError("reconciled release evidence differs: " + filename)
    print(json.dumps(result["survey-totals.json"], sort_keys=True))
