"""Replay the complete published 0.6.0 registration exceptions at MSI-component scope."""
import argparse
import gzip
import json
import runpy
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
REPLAY = runpy.run_path(str(ROOT / "cpython-windows/retrospective/verify.py"))
KITS = runpy.run_path(str(ROOT / "windows-server-kits/registrations.py"))
DOTNET = runpy.run_path(str(ROOT / "dotnet-visual-studio/adjudication/verify.py"))
CATALOGUE_SHA256 = "58c9b041730aa69ebbb88c1623a03d99be15011f4df4ae1101775ddd8b38ad84"


def ledger(path):
    return [json.loads(line) for line in path.read_text().splitlines()]


def check_sources(rows):
    # Map the signed component title to a pre-existing family in the release survey.
    releases = [r for folder in ("windows-server-kits", "visual-studio")
                for r in ledger(ROOT / folder / "installers.jsonl")]
    for row in rows:
        fields = ("installer_product", "upgrade_code", "signer_cn")
        families = {r["catalogue_id"] for r in releases if all(row[k] == r[k] for k in fields)}
        if families != {row["catalogue_id"]}:
            raise ValueError("signed installer lacks a unique published component definition")


def component_label(item, files, receipts):
    if item["source"] != "uninstall_registry" or item["windows_installer"] is not True:
        raise ValueError("observation is not a native MSI registration")
    fields = (item["product_code"], item["display_version"], item["display_name"], item["declared_publisher"])
    hashes = {file["content_sha256"] for file in files}
    row, = [r for r in receipts if r["sha256"] in hashes and
            (r["product_code"], r["version"], r["installer_product"], r["manufacturer"]) == fields]
    return {"device": item["device"], "application": item["installation"], "entry": row["catalogue_id"],
            "source": f"Archived MSI SHA-256 and ARP ProductCode, version, title and publisher agree with "
                      f"Microsoft-signed MSI {row['sha256']} from {row['url']}"}


def replay(evaluator, work):
    receipts = ledger(HERE / "installers.jsonl")
    check_sources(receipts)
    prior = json.loads((HERE.parent / "results.json").read_bytes())
    archive = json.loads((ROOT / "cpython-windows/retrospective/results.json").read_bytes())
    dotnet = json.loads((ROOT / "dotnet-visual-studio/adjudication/results.json").read_bytes())
    releases = ledger(ROOT / "dotnet-visual-studio/installers.jsonl")
    scopes = DOTNET["adjudicate"](dotnet["bundles"])
    if scopes != dotnet["registration_disagreements"]:
        raise ValueError("archived signed bundle versus child comparison differs")
    sha = REPLAY["sha"]
    catalogue = REPLAY["compiled"](evaluator, ROOT, work / "catalogue.json", CATALOGUE_SHA256)
    changes, results = [], {}
    for host in KITS["HOSTS"]:
        native = ROOT / "pilot/native" / host
        for name in ("observations.jsonl.gz", "evaluator-inventory.json.gz"):
            if sha((native / name).read_bytes()) != archive[host][name + "_sha256"]:
                raise ValueError("published image digest differs")
        dest = work / host
        KITS["derive"](host, dest)
        inv, labs = dest / "inventory.json", dest / "labels.json"
        inventory = json.loads(inv.read_bytes())
        labels = {REPLAY["key"](r): r for r in json.loads(labs.read_bytes())}
        if (sha(inv.read_bytes()) != prior[host]["inventory_sha256"]
                or sha(labs.read_bytes()) != prior[host]["labels_sha256"]):
            raise ValueError("published inventory or labels differ")
        old = REPLAY["score"](evaluator, catalogue, inv, labs)
        if old != gzip.decompress((HERE.parent / host / "report.json.gz").read_bytes()):
            raise ValueError("original report differs")
        matches = REPLAY["matched_rows"](evaluator, catalogue, inventory, list(labels.values()), dest)
        with gzip.open(native / "observations.jsonl.gz", "rt", encoding="utf-8-sig") as stream:
            observations = {(r["device"], r["installation"]): r for r in map(json.loads, stream) if "installation" in r}
        files = {REPLAY["key"](r): r["files"] for r in inventory}
        disputed = {REPLAY["key"](r["original_reference"]): r for r in scopes[host]}
        for key, match in sorted(matches.items()):
            previous = labels.get(key)
            if previous and previous["entry"] == match["matched_entry"]:
                continue
            if previous:
                scope = disputed.pop(key)
                if scope["original_reference"] != previous or scope["scope"] != "embedded MSI registration":
                    raise ValueError("signed child does not resolve the original family disagreement")
                label = scope["signed_registration_reference"]
                entries = {r["catalogue_id"] for r in releases if r["sha256"] == scope["source_msi_sha256"]}
                if entries != {label["entry"]}:
                    raise ValueError("signed child bytes do not identify the referenced component")
            else:
                label = component_label(observations[key], files[key], receipts)
            if REPLAY["key"](label) != key or label["entry"] != match["matched_entry"]:
                raise ValueError("independent MSI reference contradicts the catalogue match")
            changes.append({"host": host, "previous_entry": previous["entry"] if previous else None, "label": label})
            labels[key] = label
        if disputed:
            raise ValueError("not all recorded disagreements were encountered")
        labs.write_text(json.dumps([labels[k] for k in sorted(labels)], indent=2, ensure_ascii=False) + "\n")
        report = json.loads(REPLAY["score"](evaluator, catalogue, inv, labs))
        original = json.loads(old)
        after = REPLAY["matched_rows"](evaluator, catalogue, inventory, list(labels.values()), dest)
        if ({k: r["matched_entry"] for k, r in after.items()} != {k: r["matched_entry"] for k, r in matches.items()}
                or list(map(REPLAY["key"], report["sample"])) != list(map(REPLAY["key"], original["sample"]))
                or len(matches) != report["matched"] or len(inventory) != report["observations"]
                or any(r["label"] != labels[k] or labels[k]["entry"] != r["matched_entry"] for k, r in after.items())):
            raise ValueError("full-population or sampled identity comparison differs")
        sample = report.pop("sample")
        results[host] = {**report, "sample": len(sample), "all_matches_confirmed": len(matches),
                         "candidate_labels_sha256": sha(labs.read_bytes())}
    return {"changes": changes, "results": results}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("evaluator", type=Path)
    parser.add_argument("--export", type=Path, help="write the complete candidate labels by host to a fresh directory")
    args = parser.parse_args()
    if args.export and args.export.exists():
        parser.error("--export destination already exists")
    with tempfile.TemporaryDirectory() as directory:
        result = replay(args.evaluator.resolve(), Path(directory))
        if result != json.loads((HERE / "candidate.json").read_bytes()):
            raise ValueError("candidate differs from reproduced changes or scores")
        if args.export:
            # Preserve the already verified label bytes from this replay.
            for host in result["results"]:
                target = args.export / host
                target.mkdir(parents=True)
                (target / "labels.json").write_bytes((Path(directory) / host / "labels.json").read_bytes())
        print(json.dumps(result["results"], indent=2))
