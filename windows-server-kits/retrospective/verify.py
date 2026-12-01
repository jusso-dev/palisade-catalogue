"""Replay the original Windows inventory and reference labels against the frozen Windows kit release."""
import argparse
import gzip
import hashlib
import json
import runpy
import tempfile
from collections import Counter
from pathlib import Path


HERE = Path(__file__).resolve().parent


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def check(source, baseline, evaluator, target, record):
    shared = runpy.run_path(str(source / "cpython-windows/retrospective/verify.py"))
    archive = runpy.run_path(str(source / "dotnet-visual-studio/retrospective/verify.py"))["archive"]
    registrations = runpy.run_path(str(source / "windows-server-kits/registrations.py"))
    previous = source / "dotnet-visual-studio/retrospective"
    previous_results = json.loads((previous / "results.json").read_bytes())
    original_results = json.loads((source / "cpython-windows/retrospective/results.json").read_bytes())
    metrics = {}
    with tempfile.TemporaryDirectory() as directory:
        work = Path(directory)
        old = shared["compiled"](evaluator, baseline, work / "previous.json",
                                 "5bcd63b65b87b5a9d88231363a5199f0e8eb0ccbdacd708b04c3d55478e4c4b6")
        current = shared["compiled"](evaluator, source, work / "current.json",
                                     "58c9b041730aa69ebbb88c1623a03d99be15011f4df4ae1101775ddd8b38ad84")
        for host in registrations["HOSTS"]:
            native = source / "pilot/native" / host
            for name in ("evaluator-inventory.json.gz", "observations.jsonl.gz"):
                if sha(native / name) != original_results[host][name + "_sha256"]:
                    raise ValueError("original published input differs")
            dest = work / host
            previous_flags, new_flags = registrations["derive"](host, dest)
            prior = dest.with_name(dest.name + "-previous")
            original = dest / "original.json"
            original.write_bytes(gzip.decompress((native / "evaluator-inventory.json.gz").read_bytes()))
            inv, labs = dest / "inventory.json", dest / "labels.json"
            if (sha(prior / "inventory.json") != previous_results[host]["inventory_sha256"]
                    or sha(prior / "labels.json") != previous_results[host]["labels_sha256"]):
                raise ValueError("previous independently reproduced inventory or labels differ")
            before, after, labels, old_labels = (json.loads(f.read_bytes()) for f in (prior / "inventory.json", inv, labs, prior / "labels.json"))
            if shared["verify_changes"](json.loads(original.read_bytes()), after) != previous_flags + new_flags:
                raise ValueError("captured fields changed")
            by_key = {shared["key"](r): r for r in labels}
            if any(by_key.get(shared["key"](r)) != r for r in old_labels):
                raise ValueError("previous reference labels changed")
            prior_matches = shared["matched_rows"](evaluator, old, before, old_labels, dest)
            matches = shared["matched_rows"](evaluator, current, after, labels, dest)
            retained = sum(matches.get(k, {}).get("matched_entry") == r["matched_entry"] for k, r in prior_matches.items())
            if retained != previous_results[host]["matched"]:
                raise ValueError(f"{host} retained {retained} of {len(prior_matches)} previous identities")
            new = [r for k, r in matches.items() if k not in prior_matches]
            if any(not r["matched_entry"].startswith("com.microsoft.windowskit.msi-") for r in new) and host == "held-out-windows-2022":
                raise ValueError("unexpected native match outside the new cohort")
            evidence = Counter("unresolved" if r["label"] is None else "confirmed" if r["label"]["entry"] == r["matched_entry"]
                               else "contradictory" for r in matches.values())
            if host == "held-out-windows-2022":
                with gzip.open(native / "observations.jsonl.gz", "rt", encoding="utf-8-sig") as stream:
                    observations = {row["installation"]: row for row in map(json.loads, stream) if "installation" in row}
                kits = {}
                for line in (source / "windows-server-kits/installers.jsonl").read_text().splitlines():
                    release = json.loads(line)
                    kits.setdefault(release["catalogue_id"], release["kit"])
                groups, unresolved = Counter(), []
                for key, row in matches.items():
                    item = observations[key[1]]
                    status = "unresolved" if row["label"] is None else "correct" if row["matched_entry"] == row["label"]["entry"] else "conflict"
                    if status == "unresolved":
                        unresolved.append([item.get("display_name"), item.get("display_version"), item.get("product_code"),
                                           item.get("declared_publisher"), row["matched_entry"], "old" if key in prior_matches else "new"])
                    if key not in prior_matches:
                        groups[kits[row["matched_entry"]], item.get("display_version"), status] += 1
                source_counts = {"new_matches": [{"kit": k, "observed_version": v, "reference": s, "count": n}
                                                for (k, v, s), n in sorted(groups.items())], "unresolved": unresolved}
                if record:
                    (target / "by-source.json").write_text(json.dumps(source_counts, indent=2) + "\n")
                elif json.loads((target / "by-source.json").read_bytes()) != source_counts:
                    raise ValueError("native per-release registration counts differ")
            report = shared["score"](evaluator, current, inv, labs)
            result = json.loads(report)
            if len(matches) != result["matched"] or len(after) != result["observations"]:
                raise ValueError("full report and per-registration batches disagree")
            conflicts = dest / "reference-conflicts.json"
            archive(target / host / "report.json.gz", report, record)
            archive(target / host / "labels.json.gz", labs.read_bytes(), record)
            archive(target / host / "new-reference-conflicts.json.gz", conflicts.read_bytes(), record)
            raw = json.loads(shared["score"](evaluator, current, original, labs))
            metrics[host] = {**{k: v for k, v in result.items() if k != "sample"}, "sample": len(result["sample"]),
                             "raw_matches": raw["matched"], "previous_matches_retained": retained, "new_matches": len(new),
                             "all_matches": dict(evidence), "previous_signature_flags": previous_flags,
                             "new_signature_flags": new_flags, "new_reference_disagreements": len(json.loads(conflicts.read_bytes())),
                             "labels": len(labels), "labels_sha256": sha(labs), "inventory_sha256": sha(inv),
                             "report_sha256": hashlib.sha256(report).hexdigest()}
            print(host, json.dumps(metrics[host], sort_keys=True), flush=True)
        control = source / "pilot/winget-installation-validation/extended/two-checks-held-out"
        for name in ("inventory.json", "labels.json"):
            (work / name).write_bytes(gzip.decompress((control / (name + ".gz")).read_bytes()))
        result = json.loads(shared["score"](evaluator, current, work / "inventory.json", work / "labels.json"))
        metrics["separate_controlled_installations"] = {k: v for k, v in result.items() if k != "sample"}
        metrics["separate_controlled_installations"]["sample"] = len(result["sample"])
        print("Controlled installations", metrics["separate_controlled_installations"])
    content = (json.dumps(metrics, indent=2, sort_keys=True) + "\n").encode()
    if record:
        (target / "results.json").write_bytes(content)
    elif (target / "results.json").read_bytes() != content:
        raise ValueError("recorded results differ")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("baseline", type=Path)
    parser.add_argument("evaluator", type=Path)
    parser.add_argument("--record", type=Path, help="write archive to a new directory")
    args = parser.parse_args()
    if args.record:
        args.record.mkdir(exist_ok=False, parents=True)
    check(args.source.resolve(), args.baseline.resolve(), args.evaluator.resolve(), args.record or HERE, bool(args.record))
