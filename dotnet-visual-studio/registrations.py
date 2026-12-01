"""Add independently signed .NET registration references to a previously published Windows image."""
import argparse
import json
import runpy
from collections import defaultdict
from pathlib import Path


HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
registration = runpy.run_path(str(ROOT / "registration-fields/label_registrations.py"))
corroborate = runpy.run_path(str(ROOT / "cpython-windows/registrations.py"))["corroborate"]
read = registration["read"]
normalized = registration["normalized"]
HOSTS = ("held-out-windows-2022", "development/x64", "development/arm64")


def ledger(path):
    return [json.loads(line) for line in (path / "installers.jsonl").read_text().splitlines()]


def reconcile(prior, signed):
    """Preserve historical references and expose both sources on any disagreement."""
    labels = {(r["device"], r["application"]): r for r in prior}
    conflicts = []
    for row in signed:
        key = row["device"], row["application"]
        previous = labels.setdefault(key, row)
        if previous["entry"] != row["entry"]:
            conflicts.append({"previous": previous, "signed_registration": row})
    return [labels[key] for key in sorted(labels)], conflicts


def derive(host, output):
    base = ROOT / "pilot/native" / host
    with read(base / "evaluator-inventory.json.gz") as stream:
        inventory = json.load(stream)
    with read(ROOT / "cpython-windows/retrospective" / host / "labels.json.gz") as stream:
        prior = json.load(stream)
    releases = ledger(HERE) + [json.loads(line) for line in (HERE / "existing-identities.jsonl").read_text().splitlines()]
    references = defaultdict(list)
    for row in releases:
        key = (normalized(row["product_code"]), row["version"],
               normalized(row["installer_product"]), normalized(row["manufacturer"]))
        references[key].append(row)
    with read(base / "observations.jsonl.gz") as stream:
        signed = registration["label"](map(json.loads, stream), [], references)
    labels, conflicts = reconcile(prior, signed)
    old_flags = corroborate(inventory, ledger(ROOT / "cpython-windows"))
    new_flags = corroborate(inventory, releases)
    output.mkdir(parents=True, exist_ok=False)
    for name, data in [("inventory", inventory), ("labels", labels), ("reference-conflicts", conflicts)]:
        (output / (name + ".json")).write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n")
    return old_flags, new_flags


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("host", choices=HOSTS)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    old, new = derive(args.host, args.output)
    print(f"Confirmed previously missing MSI signature flags: {old} CPython, {new} .NET")
