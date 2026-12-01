"""Derive independently signed Windows kit registration labels without altering historical references."""
import argparse
import json
import runpy
from collections import defaultdict
from pathlib import Path


HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
PREVIOUS = runpy.run_path(str(ROOT / "dotnet-visual-studio/registrations.py"))
HOSTS = PREVIOUS["HOSTS"]


def derive(host, output):
    previous = output.parent / (output.name + "-previous")
    old_python, old_dotnet = PREVIOUS["derive"](host, previous)
    prior_labels = json.loads((previous / "labels.json").read_bytes())
    data = json.loads((previous / "inventory.json").read_bytes())
    releases = [json.loads(line) for filename in ("installers.jsonl", "existing-identities.jsonl")
                for line in (HERE / filename).read_text().splitlines()]
    norm = PREVIOUS["normalized"]
    refs = defaultdict(list)
    for r in releases:
        refs[(norm(r["product_code"]), r["version"], norm(r["installer_product"]), norm(r["manufacturer"]))].append(r)
    with PREVIOUS["read"](ROOT / "pilot/native" / host / "observations.jsonl.gz") as stream:
        signed = PREVIOUS["registration"]["label"](map(json.loads, stream), [], refs)
    labels, conflicts = PREVIOUS["reconcile"](prior_labels, signed)
    flags = PREVIOUS["corroborate"](data, releases)
    output.mkdir(parents=True, exist_ok=False)
    for name, value in (("inventory", data), ("labels", labels), ("reference-conflicts", conflicts)):
        (output / (name + ".json")).write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n")
    return old_python + old_dotnet, flags


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("host", choices=HOSTS)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    before, new = derive(args.host, args.output)
    print(f"{before} previously corroborated signature flags; {new} further exact signed Windows kit files")
