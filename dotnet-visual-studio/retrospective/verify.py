"""Reproduce the full fixed-denominator .NET component replay against the frozen 0.4.0 baseline."""
import argparse
import gzip
import hashlib
import json
import runpy
import tempfile
from collections import Counter
from pathlib import Path


HERE = Path(__file__).resolve().parent


def archive(path, content, record):
    if record:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(gzip.compress(content, mtime=0))
    elif gzip.decompress(path.read_bytes()) != content:
        raise ValueError(f"archive differs: {path}")


def digest(data):
    return hashlib.sha256(data).hexdigest()


def image(source, folder, evaluator, current, previous, host, api, registration, target, record):
    original = source / "pilot/native" / host
    derived = folder / host
    before, added = registration["derive"](host, derived)
    raw = derived / "original.json"
    raw.write_bytes(gzip.decompress((original / "evaluator-inventory.json.gz").read_bytes()))
    inventory, labels = derived / "inventory.json", derived / "labels.json"
    original_data = json.loads(raw.read_bytes())
    derived_data = json.loads(inventory.read_bytes())
    if api["verify_changes"](original_data, derived_data) != before + added:
        raise ValueError("additional changes to captured registry or file facts")
    baseline_data = json.loads(raw.read_bytes())
    if registration["corroborate"](baseline_data, registration["ledger"](source / "cpython-windows")) != before:
        raise ValueError("previously corroborated flags differ")
    prior_archive = source / "cpython-windows/retrospective"
    old_score = json.loads((prior_archive / "results.json").read_bytes())[host]
    if (digest((json.dumps(baseline_data, ensure_ascii=False, indent=2) + "\n").encode()) != old_score["inventory_sha256"]
            or digest((original / "observations.jsonl.gz").read_bytes()) != old_score["observations.jsonl.gz_sha256"]
            or digest((original / "evaluator-inventory.json.gz").read_bytes()) != old_score["evaluator-inventory.json.gz_sha256"]):
        raise ValueError("historical input or derived CPython evidence differs")
    references = json.loads(labels.read_bytes())
    old_labels = json.loads(gzip.decompress((prior_archive / host / "labels.json.gz").read_bytes()))
    by_key = {api["key"](row): row for row in references}
    conflicts = (derived / "reference-conflicts.json").read_bytes()
    for conflict in json.loads(conflicts):
        historical, signed = conflict["previous"], conflict["signed_registration"]
        if api["key"](historical) != api["key"](signed) or historical["entry"] == signed["entry"]:
            raise ValueError("invalid registration disagreement record")
    if any(by_key.get(api["key"](row)) != row for row in old_labels):
        raise ValueError("changed a previously published reference label")
    prior = api["matched_rows"](evaluator, previous, baseline_data, old_labels, derived)
    matches = api["matched_rows"](evaluator, current, derived_data, references, derived)
    if (len(prior) != old_score["report"]["matched"]
            or any(matches.get(k, {}).get("matched_entry") != v["matched_entry"] for k, v in prior.items())):
        raise ValueError("lost or reassigned a previous identity")
    new = [item for k, item in matches.items() if k not in prior]
    if any(not item["matched_entry"].startswith("com.microsoft.dotnet.msi-") for item in new):
        raise ValueError("unexpected newly matched family")
    evidence = Counter()
    for item in matches.values():
        if item["label"] is None:
            evidence["unresolved"] += 1
        elif item["label"]["entry"] == item["matched_entry"]:
            evidence["confirmed"] += 1
        else:
            evidence["contradictory"] += 1
    report = api["score"](evaluator, current, inventory, labels)
    outcome = json.loads(report)
    if len(matches) != outcome["matched"] or len(original_data) != outcome["observations"]:
        raise ValueError("batch evidence and full report disagree")
    raw_report = json.loads(api["score"](evaluator, current, raw, labels))
    archive(target / host / "report.json.gz", report, record)
    archive(target / host / "labels.json.gz", labels.read_bytes(), record)
    archive(target / host / "reference-conflicts.json.gz", conflicts, record)
    return {"observations": len(original_data), "raw_matches": raw_report["matched"], "matched": len(matches),
            "previous_retained": len(prior), "new_matches": len(new), "labels": len(references),
            "previously_corroborated_flags": before, "additional_corroborated_flags": added,
            "sample": len(outcome["sample"]), "false_in_sample": outcome["false_in_sample"],
            "unlabelled_in_sample": outcome["unlabelled_in_sample"], "ambiguous": outcome["ambiguous"],
            "passed": outcome["passed"], "all_matches": dict(evidence), "reference_disagreements": len(json.loads(conflicts)),
            "report_sha256": digest(report), "labels_sha256": digest(labels.read_bytes()),
            "inventory_sha256": digest(inventory.read_bytes())}


def verify(source, baseline, evaluator, target, record):
    api = runpy.run_path(str(source / "cpython-windows/retrospective/verify.py"))
    registration = runpy.run_path(str(source / "dotnet-visual-studio/registrations.py"))
    with tempfile.TemporaryDirectory() as directory:
        folder = Path(directory)
        previous = api["compiled"](evaluator, baseline, folder / "previous.json",
                                   "b1d3d464dbfa951243e0a261e6b605237fa8c74c273f612862ce173677aca5ad")
        current = api["compiled"](evaluator, source, folder / "current.json",
                                  "5bcd63b65b87b5a9d88231363a5199f0e8eb0ccbdacd708b04c3d55478e4c4b6")
        results = {}
        for host in registration["HOSTS"]:
            results[host] = image(source, folder, evaluator, current, previous, host, api, registration, target, record)
            print(host, json.dumps(results[host], sort_keys=True), flush=True)
        study = source / "pilot/winget-installation-validation/extended/two-checks-held-out"
        for filename in ("inventory.json", "labels.json"):
            (folder / filename).write_bytes(gzip.decompress((study / (filename + ".gz")).read_bytes()))
        controlled = json.loads(api["score"](evaluator, current, folder / "inventory.json", folder / "labels.json"))
        results["separate_controlled_installations"] = {k: v for k, v in controlled.items() if k != "sample"}
        results["separate_controlled_installations"]["sample"] = len(controlled["sample"])
        print("Controlled installations", results["separate_controlled_installations"], flush=True)
    encoded = (json.dumps(results, sort_keys=True, indent=2) + "\n").encode()
    if record:
        (target / "results.json").write_bytes(encoded)
    elif encoded != (target / "results.json").read_bytes():
        raise ValueError("replay metrics differ")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("baseline", type=Path)
    parser.add_argument("evaluator", type=Path)
    parser.add_argument("--record", type=Path, help="write archive to a new directory")
    args = parser.parse_args()
    if args.record:
        args.record.mkdir(exist_ok=False, parents=True)
    verify(args.source.resolve(), args.baseline.resolve(), args.evaluator.resolve(),
           args.record or HERE, bool(args.record))
