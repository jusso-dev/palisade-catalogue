"""Measure the fixed native registration groups with the frozen Palisade evaluator."""

import argparse
import gzip
import json
import subprocess
import tempfile
from collections import defaultdict
from pathlib import Path


def group(row):
    if row["source"] == "appx_registration":
        return "appx_framework" if row.get("is_framework") else "appx_non_framework"
    if row["source"] != "uninstall_registry":
        raise ValueError("unexpected registration source")
    release = (row.get("release_type") or "").casefold()
    if (
        row.get("system_component")
        or row.get("has_parent")
        or release in {"update", "hotfix", "security update", "update rollup"}
    ):
        return "registry_component_child_or_update"
    return (
        "registry_named_top_level"
        if row.get("display_name")
        else "registry_unnamed_top_level"
    )


def read_gzip(path):
    return gzip.decompress(path.read_bytes())


def summarize(folder, catalogue, evaluator):
    observed = [
        json.loads(line)
        for line in read_gzip(folder / "observations.jsonl.gz").splitlines()
    ]
    groups = {
        r["installation"]: group(r) for r in observed if r["type"] == "observation"
    }
    inventory = json.loads(read_gzip(folder / "evaluator-inventory.json.gz"))
    labels = json.loads(read_gzip(folder / "labels.json.gz"))
    by_group = defaultdict(list)
    for row in inventory:
        by_group[groups[row["application"]]].append(row)
    results = {}
    with tempfile.TemporaryDirectory() as directory:
        temp = Path(directory)
        mappings = temp / "labels.json"
        observations = temp / "inventory.json"
        for category, rows in sorted(by_group.items()):
            refs = [r for r in labels if groups[r["application"]] == category]
            mappings.write_text(json.dumps(refs), encoding="utf-8")
            observations.write_text(json.dumps(rows), encoding="utf-8")
            cmd = [evaluator, "catalogue", "pilot", catalogue, observations, mappings]
            run = subprocess.run(cmd, capture_output=True)
            if run.returncode not in (0, 1) or not run.stdout:
                raise RuntimeError("Palisade could not evaluate the registration group")
            report = json.loads(run.stdout)
            results[category] = {
                "observed_registrations": len(rows),
                "reference_labels": len(refs),
                "matched": report["matched"],
                "ambiguous": report["ambiguous"],
                "sample_size": len(report["sample"]),
                "unlabelled_in_sample": report["unlabelled_in_sample"],
                "false_in_sample": report["false_in_sample"],
            }
    if sum(r["observed_registrations"] for r in results.values()) != len(inventory):
        raise ValueError("registration groups do not partition the original image")
    return results


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("cohort", type=Path)
    parser.add_argument("catalogue", type=Path)
    parser.add_argument("--evaluator", default="palisade-server")
    parser.add_argument(
        "--check",
        action="store_true",
        help="compare every recomputed count with the archived strata.json",
    )
    args = parser.parse_args()
    calculated = summarize(args.cohort, args.catalogue, args.evaluator)
    if args.check:
        if calculated != json.loads((args.cohort / "strata.json").read_bytes()):
            raise SystemExit("archived stratum counts differ from the evaluator")
        print(f"Verified all counts for {len(calculated)} registration groups")
    else:
        print(json.dumps(calculated, indent=2))
