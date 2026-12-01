"""Replay original Windows registrations with the frozen catalogue and independent labels."""
import argparse
import gzip
import hashlib
import json
import subprocess
import sys
import tempfile
from collections import Counter
from pathlib import Path


HERE = Path(__file__).resolve().parent


def sha(data):
    return hashlib.sha256(data).hexdigest()


def compiled(evaluator, source, output, digest):
    data = subprocess.check_output([evaluator, "catalogue", "build", source])
    if sha(data) != digest:
        raise ValueError("frozen catalogue digest differs")
    output.write_bytes(data)
    return output


def score(evaluator, catalogue, inventory, labels):
    proc = subprocess.run([evaluator, "catalogue", "pilot", catalogue, inventory, labels],
                          stdout=subprocess.PIPE, check=False)
    if proc.returncode not in (0, 1):
        raise ValueError(f"evaluator failed with exit code {proc.returncode}")
    return proc.stdout


def key(row):
    return row["device"], row["application"]


def matched_rows(evaluator, catalogue, registrations, references, folder):
    # Whole-image reports retain at most 200 matches. Ask for every identity in smaller slices.
    inventory, labels = folder / "batch.json", folder / "batch-labels.json"
    matches = {}
    for start in range(0, len(registrations), 100):
        batch = registrations[start:start + 100]
        keys = set(map(key, batch))
        inventory.write_text(json.dumps(batch))
        labels.write_text(json.dumps([row for row in references if key(row) in keys]))
        part = json.loads(score(evaluator, catalogue, inventory, labels))
        if part["matched"] != len(part["sample"]):
            raise ValueError("incomplete matched identities")
        for row in part["sample"]:
            if key(row) in matches:
                raise ValueError("registration counted twice")
            matches[key(row)] = row
    return matches


def verify_changes(original, derived):
    # Remove only newly witnessed flags from a copy and require every original field and row back.
    copy = json.loads(json.dumps(derived))
    changes = 0
    for before, after in zip(original, copy, strict=True):
        for old, new in zip(before["files"], after["files"], strict=True):
            if old == new:
                continue
            previous = old["installer"]["value"]
            current = new["installer"]["value"]
            if "signature_valid" in previous or current.pop("signature_valid") is not True:
                raise ValueError("changed an existing signature observation")
            changes += 1
    if copy != original:
        raise ValueError("derived inventory changed another observation")
    return changes


def verify_image(source, evaluator, current, previous, folder, tag, expected):
    base = source / "pilot/native" / tag
    dest = folder / tag
    frozen = HERE / tag
    for filename in ("observations.jsonl.gz", "evaluator-inventory.json.gz"):
        if sha((base / filename).read_bytes()) != expected[filename + "_sha256"]:
            raise ValueError("original captured input differs")
    prior_labels = base / "labels.json.gz"
    if tag == "held-out-windows-2022":
        prior_labels = source / "registration-fields/retrospective/labels.json.gz"
    subprocess.run([sys.executable, source / "cpython-windows/registrations.py",
                    base / "observations.jsonl.gz", base / "evaluator-inventory.json.gz",
                    prior_labels, dest], check=True)
    inventory, labels = dest / "inventory.json", dest / "labels.json"
    original = dest / "original.json"
    original.write_bytes(gzip.decompress((base / "evaluator-inventory.json.gz").read_bytes()))
    raw, derived, references = (json.loads(path.read_bytes()) for path in (original, inventory, labels))
    if (verify_changes(raw, derived) != expected["corroborated_flags"]
            or sha(inventory.read_bytes()) != expected["inventory_sha256"]
            or sha(labels.read_bytes()) != expected["labels_sha256"]
            or len(references) != expected["labels"]
            or labels.read_bytes() != gzip.decompress((frozen / "labels.json.gz").read_bytes())):
        raise ValueError("independent evidence or derived inventory differs")
    report = score(evaluator, current, inventory, labels)
    if sha(report) != expected["report_sha256"] or report != gzip.decompress((frozen / "report.json.gz").read_bytes()):
        raise ValueError("deterministic sample differs")
    outcome = json.loads(report)
    if len(outcome.pop("sample")) != expected["sample"] or outcome != expected["report"]:
        raise ValueError("image score differs")
    if json.loads(score(evaluator, current, original, labels))["matched"] != expected["raw_matches"]:
        raise ValueError("score for the untouched capture differs")

    baseline = matched_rows(evaluator, previous, raw, references, dest)
    matches = matched_rows(evaluator, current, derived, references, dest)
    if len(baseline) != expected["previous_matches_retained"] or any(
            matches.get(identity, {}).get("matched_entry") != row["matched_entry"] for identity, row in baseline.items()):
        raise ValueError("a previous match was lost or changed identity")
    totals = Counter()
    for row in matches.values():
        if row["label"] is None:
            totals["unresolved"] += 1
        elif row["label"]["entry"] == row["matched_entry"]:
            totals["correct"] += 1
        else:
            totals["contradiction"] += 1
    python_matches = sum(row["matched_entry"].startswith("org.python.cpython.msi-") for row in matches.values())
    if (totals != expected["complete"] or len(matches) != outcome["matched"]
            or python_matches != expected["cpython_matches"]):
        raise ValueError("full-population registration comparison differs")
    print(f"{tag}: {len(matches)}/{len(raw)}, {python_matches} CPython, "
          f"{len(baseline)} prior matches retained, {dict(totals)}")


def verify(source, baseline, evaluator):
    images = json.loads((HERE / "results.json").read_bytes())
    with tempfile.TemporaryDirectory() as directory:
        folder = Path(directory)
        current = compiled(evaluator, source, folder / "0.4.0.json",
                           "b1d3d464dbfa951243e0a261e6b605237fa8c74c273f612862ce173677aca5ad")
        previous = compiled(evaluator, baseline, folder / "0.3.1.json",
                            "f2e5fc5e9e7dd921c631037b4c68db53539c3eba397bcf6dc93944fc69b0fcee")
        for tag, expected in images.items():
            verify_image(source, evaluator, current, previous, folder, tag, expected)
        controlled = source / "pilot/winget-installation-validation/extended/two-checks-held-out"
        for name in ("inventory.json", "labels.json"):
            (folder / name).write_bytes(gzip.decompress((controlled / (name + ".gz")).read_bytes()))
        control = json.loads(score(evaluator, current, folder / "inventory.json", folder / "labels.json"))
        if (control["matched"], control["observations"], len(control["sample"]), control["ambiguous"],
                control["unlabelled_in_sample"], control["false_in_sample"]) != (230, 491, 200, 0, 0, 0):
            raise ValueError("controlled installation sample changed")
        print("Separate controlled installation study: 230/491, 200/200 sample labels agree")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path, help="frozen 0.4.0 catalogue and reference labeller")
    parser.add_argument("baseline", type=Path, help="previous 0.3.1 catalogue")
    parser.add_argument("evaluator", type=Path, help="strict Palisade evaluator")
    args = parser.parse_args()
    verify(args.source.resolve(), args.baseline.resolve(), args.evaluator.resolve())
