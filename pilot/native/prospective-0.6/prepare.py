"""Apply the preregistered cohort gate and independent registration references before scoring."""
import argparse
import hashlib
import json
import re
import subprocess
from collections import defaultdict
from pathlib import Path


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
COLLECTOR = "5732769c79dc6e055e32392974317ab09473526975a5305ae8c5d667abf8f4dc"
INSPECTOR_REVISION = "bff4340dd18228556f3eca5b5694ad00e107a8ea"
CATALOGUE = "58c9b041730aa69ebbb88c1623a03d99be15011f4df4ae1101775ddd8b38ad84"


def lines(path):
    return [json.loads(line) for line in path.read_text(encoding="utf-8-sig").splitlines() if line.strip()]


def norm(value):
    return (value or "").strip().casefold()


def source_index():
    msi, packages, arp = defaultdict(list), defaultdict(list), defaultdict(list)
    manufacturer = {digest: name for name, digests in json.loads((ROOT / "registration-fields/manufacturers.json").read_bytes()).items() for digest in digests}
    # The WinGet ledger records package release versions. Its signed package records supply PFNs.
    rows = [r for r in lines(ROOT / "evidence.jsonl") if r["kind"] == "signed_package"]
    for directory in ("visual-studio", "windows-sdk", "dotnet-runtime", "cpython-windows", "dotnet-visual-studio", "windows-server-kits"):
        rows.extend(lines(ROOT / directory / "installers.jsonl"))
        existing = ROOT / directory / "existing-identities.jsonl"
        if existing.is_file():
            rows.extend(lines(existing))
    for row in rows:
        source = {"entry": row["catalogue_id"], "sha256": row["sha256"], "url": row["url"]}
        if row["kind"] == "signed_installer":
            key = norm(row["product_code"]), row["version"], norm(row["installer_product"])
            msi[key].append({**source, "publisher": row.get("manufacturer") or manufacturer.get(row["sha256"]),
                             "basis": "signed MSI registration"})
        elif row["kind"] == "signed_package":
            packages[norm(row["pfn"])].append({**source, "signer_dn_sha256": row["signer_dn_sha256"], "basis": "signed package identity"})
    for row in lines(HERE / "winget-arp.jsonl"):
        key = (norm(row["ProductCode"]), row["DisplayVersion"], norm(row["DisplayName"]), norm(row["Publisher"]))
        arp[key].append({"entry": row["entry"], "sha256": row["sha256"], "url": row["manifest"],
                         "msi": row["type"] in ("msi", "wix"), "basis": "WinGet typed ARP registration"})
    return msi, packages, arp


def evidence(row, indexes):
    msi, packages, arp = indexes
    if row["source"] == "appx_registration":
        subject = row.get("manifest_publisher") or ""
        dn = hashlib.sha256(subject.encode()).hexdigest()
        return [r for r in packages.get(norm(row.get("pfn")), []) if r["signer_dn_sha256"] == dn]
    if row["source"] != "uninstall_registry":
        raise ValueError("unexpected native registration source")
    key = norm(row.get("product_code")), row.get("display_version"), norm(row.get("display_name"))
    pub = norm(row.get("declared_publisher"))
    flag = row.get("windows_installer")
    found = []
    if flag is True and all(key):
        release = msi.get(key, [])
        with_manufacturer = [r for r in release if r["publisher"]]
        found.extend(r for r in with_manufacturer if norm(r["publisher"]) == pub)
        if not with_manufacturer:
            found.extend(release)
    if isinstance(flag, bool) and all(key) and pub:
        found.extend(r for r in arp.get((*key, pub), []) if r["msi"] == flag)
    return sorted(found, key=lambda r: (r["entry"], r["basis"], r["sha256"]))


def gate(provenance, revision):
    if (provenance["catalogue_commit"] != revision or provenance["inspector_commit"] != INSPECTOR_REVISION
            or provenance["collector_sha256"] != COLLECTOR or int(provenance["public_trust_anchors"]) < 1
            or not re.fullmatch("[0-9a-f]{64}", provenance["inspector_sha256"])
            or not re.fullmatch("[0-9a-f]{64}", provenance["inventory_sha256"])
            or int(provenance["run_attempt"]) != 1):
        raise ValueError("frozen dispatch, toolchain or first-attempt provenance differs")
    device = re.fullmatch(r"gha/win22/([0-9]{8})[.]([0-9]+)[.]([0-9]+)/x64", provenance["device"])
    if not device or (int(device[1]), int(device[2])) <= (20261123, 376):
        raise ValueError("ineligible image: a newer independent Windows Server 2022 image release is required")


def prepare(inventory, provenance_path, tool_directory, output, run_id):
    revision = subprocess.check_output(["git", "-C", ROOT, "rev-parse", "HEAD"], text=True).strip()
    subprocess.run(["git", "-C", ROOT, "diff", "--quiet", "HEAD"], check=True)
    provenance = json.loads(provenance_path.read_text(encoding="utf-8-sig"))
    gate(provenance, revision)
    if not re.fullmatch(r"[1-9][0-9]*", run_id) or str(provenance["run_id"]) != run_id:
        raise ValueError("artefacts are from a different GitHub dispatch")
    for filename, field in (("pal.exe", "inspector_sha256"), ("collect.ps1", "collector_sha256")):
        if hashlib.sha256((tool_directory / filename).read_bytes()).hexdigest() != provenance[field]:
            raise ValueError("pinned-inspector artifact does not match the capture")
    if hashlib.sha256(inventory.read_bytes()).hexdigest() != provenance["inventory_sha256"]:
        raise ValueError("original capture digest differs")
    rows = lines(inventory)
    header, = [r for r in rows if r["type"] == "metadata"]
    device = provenance["device"]
    if (header.get("schema") != "palisade.public-windows-inventory.v1" or header.get("image_os") != "win22"
            or f"gha/win22/{header.get('image_version')}/x64" != device or norm(header.get("architecture")) not in ("amd64", "x64")
            or not header.get("pal_supplied") or any(r["device"] != device for r in rows)):
        raise ValueError("cohort metadata does not match the selected image")
    installs = sorted((r for r in rows if r["type"] == "observation"), key=lambda r: r["installation"])
    if (not installs or len(installs) != header["observation_count"] or len(installs) != provenance["observed_registrations"]
            or len({r["installation"] for r in installs}) != len(installs)):
        raise ValueError("incomplete or duplicated registration denominator")
    indexes = source_index()
    labels, witnesses = [], []
    for row in installs:
        key = {"device": device, "application": row["installation"]}
        candidates = evidence(row, indexes)
        ids = {r["entry"] for r in candidates}
        witnesses.append({**key, "status": "unique" if len(ids) == 1 else "conflict" if ids else "unknown", "sources": candidates})
        if len(ids) == 1:
            r = candidates[0]
            labels.append({**key, "entry": r["entry"], "source": f"{r['basis']}, SHA-256 {r['sha256']} at {r['url']}"})
    files = {}
    for r in rows:
        if r["type"] == "file":
            fact = r["facts"]
            if files.setdefault(fact["sha256"], fact.get("fileid")) != fact.get("fileid"):
                raise ValueError("contradictory file identities for one observed hash")
    observations = []
    for r in installs:
        hashes = sorted({file["sha256"] for file in r["files"] if file["relation"] in ("registered_msi", "registered_app_executable")})
        if set(hashes) - files.keys():
            raise ValueError("collector references a missing file")
        observations.append({"device": device, "application": r["installation"], "files": [files[h] for h in hashes if files[h]]})
    output.mkdir(exist_ok=False, parents=True)
    digests = {}
    for name, data in (("labels", labels), ("reference-ledger", witnesses), ("inventory", observations)):
        content = (json.dumps(data, ensure_ascii=False, indent=2) + "\n").encode()
        (output / (name + ".json")).write_bytes(content)
        digests[name] = hashlib.sha256(content).hexdigest()
    (output / "prepared.json").write_text(json.dumps({"dispatch_revision": revision, "provenance": provenance, "sha256": digests,
                                                       "observations": len(installs), "labels": len(labels)}, sort_keys=True, indent=2) + "\n")
    print(f"{len(installs)} observed registrations, {len(labels)} independent labels; SHA-256 of labels {digests['labels']}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("capture", type=Path)
    parser.add_argument("provenance", type=Path)
    parser.add_argument("pinned_inspector", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--run-id", required=True, help="GitHub run ID retained at the authorized first dispatch")
    args = parser.parse_args()
    prepare(args.capture, args.provenance, args.pinned_inspector, args.output, args.run_id)
