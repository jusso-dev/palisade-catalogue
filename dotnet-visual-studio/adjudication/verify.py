"""Compare original WinGet package registrations and signed .NET component registrations."""
import argparse
import gzip
import hashlib
import json
import re
import runpy
import subprocess
import tempfile
import urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path

import yaml


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
BURN = runpy.run_path(str(ROOT / "dotnet-runtime/verify_bundle.py"))


def fetch(url, limit):
    with urllib.request.urlopen(urllib.request.Request(url, headers={"Accept-Encoding": "identity"}), timeout=45) as response:
        content = response.read(limit + 1)
    if len(content) > limit:
        raise ValueError("source exceeds download bound")
    return content


def source_check(rows):
    for package in sorted({row["id"] for row in rows}):
        members = [row for row in rows if row["id"] == package]
        ref = members[0]
        winget = fetch(ref["winget_manifest_url"], 256 * 1024)
        release = fetch(ref["dotnet_metadata_url"], 8 * 1024**2)
        if (hashlib.sha256(winget).hexdigest() != ref["winget_manifest_sha256"]
                or hashlib.sha256(release).hexdigest() != ref["dotnet_metadata_sha256"]):
            raise ValueError("pinned source metadata changed")
        manifest = yaml.safe_load(winget)
        runtime, = [r["runtime"] for r in json.loads(release)["releases"]
                    if (r.get("runtime") or {}).get("version") == manifest["PackageVersion"]]
        installers = {r["Architecture"]: r for r in manifest["Installers"] if r["InstallerType"] == "burn"}
        if set(installers) != {"x64", "x86", "arm64"} or len(members) != len(installers):
            raise ValueError("incomplete Windows release cohort")
        for row in members:
            original = installers[row["rid"].removeprefix("win-")]
            asset, = [a for a in runtime["files"] if a["rid"] == row["rid"] and a["name"].endswith(".exe")]
            if (manifest["PackageIdentifier"] != row["id"] or manifest["PackageVersion"] != row["version"]
                    or original["InstallerUrl"] != row["url"] or original["InstallerSha256"].lower() != row["sha256"]
                    or asset["hash"].lower() != row["sha512"] or original["AppsAndFeaturesEntries"] != [row["registration"]]
                    or original["ProductCode"].upper() != row["registration"]["ProductCode"].upper()):
                raise ValueError("source release or registration properties differ")


def member(cabextract, file, name):
    return subprocess.check_output([cabextract, "-p", "-F", name, file])


def measure(row, setups, pal, anchors, cabextract):
    file = setups / (row["sha256"] + ".exe")
    if file.stat().st_size != row["size"] or not 0 < row["size"] <= 40 * 1024**2:
        raise ValueError("original setup length differs")
    raw = file.read_bytes()
    if hashlib.sha256(raw).hexdigest() != row["sha256"] or hashlib.sha512(raw).hexdigest() != row["sha512"]:
        raise ValueError("setup differs from original WinGet or .NET release digests")
    _, signer = BURN["inspect"](file, pal, anchors)
    with tempfile.TemporaryDirectory() as directory:
        folder = Path(directory)
        ux, cab = folder / "ux.cab", folder / "attached.cab"
        ux.write_bytes(BURN["cabinet"](raw, raw.index(b"MSCF")))
        doc = ET.fromstring(member(cabextract, ux, "0"))
        registration, = doc.findall("{*}Registration")
        arp = registration.find("{*}Arp").attrib
        expected = row["registration"]
        if (registration.get("Id").upper() != expected["ProductCode"].upper()
                or registration.get("Version") != expected["DisplayVersion"]
                or any(arp[key] != expected[key] for key in ("DisplayVersion", "DisplayName", "Publisher"))):
            raise ValueError("independently signed setup and WinGet disagree on the bundle's own registration")
        container, = doc.findall("{*}Container")
        size = int(container.get("FileSize"))
        parts = [raw[m.start():m.start()+size] for m in re.finditer(b"MSCF", raw)
                 if m.start() + size <= len(raw)
                 and int.from_bytes(raw[m.start()+8:m.start()+12], "little") == size]
        data, = [part for part in parts if hashlib.sha1(part).hexdigest() == container.get("Hash").lower()]
        cab.write_bytes(data)
        payloads = {node.get("Id"): node for node in doc.findall("{*}Payload")}
        components = []
        for package in doc.findall(".//{*}MsiPackage"):
            payload = payloads[package.get("Id")]
            source = payload.get("SourcePath")
            if (payload.get("Container") != container.get("Id") or payload.get("Packaging") != "embedded"
                    or not re.fullmatch(r"a[0-9]+", source)
                    or {p.get("Id") for p in package.findall("{*}PayloadRef")} != {package.get("Id")}):
                raise ValueError("unbound WiX MSI reference")
            content = member(cabextract, cab, source)
            if len(content) != int(payload.get("FileSize")) or hashlib.sha1(content).hexdigest() != payload.get("Hash").lower():
                raise ValueError("MSI bytes differ from the signed setup manifest")
            msi_file = folder / "package.msi"
            msi_file.write_bytes(content)
            inspected, msi_signer = BURN["inspect"](msi_file, pal, anchors)
            msi = inspected["installer"]["value"]
            code, upgrade = msi["product_code"].upper(), msi["upgrade_code"].upper()
            if (not msi["signature_valid"] or code != package.get("ProductCode").upper()
                    or upgrade not in {child.get("Id").upper() for child in package.findall("{*}RelatedPackage")}
                    or msi["product_version"] != package.get("Version") or msi["manufacturer"] != "Microsoft Corporation"
                    or inspected["content_sha256"] != hashlib.sha256(content).hexdigest()):
                raise ValueError("signed MSI registration differs from its parent setup")
            components.append({"member": package.get("Id"), "sha256": inspected["content_sha256"], "product_code": code,
                               "upgrade_code": upgrade, "version": msi["product_version"], "name": msi["product_name"],
                               "publisher": msi["manufacturer"], "leaf_sha256": msi_signer["leaf"]["sha256_thumbprint"]})
    return {"bundle_sha256": row["sha256"], "winget": row["id"], "rid": row["rid"], "bundle_arp": expected,
            "leaf_sha256": signer["leaf"]["sha256_thumbprint"], "root_sha256": signer["root"]["sha256_thumbprint"],
            "components": components}


def gz(path):
    return json.loads(gzip.decompress(path.read_bytes()).decode("utf-8-sig"))


def adjudicate(bundles):
    hosts = {}
    for host in ("held-out-windows-2022", "development/x64", "development/arm64"):
        base = ROOT / "pilot/native" / host
        with gzip.open(base / "observations.jsonl.gz", "rt", encoding="utf-8-sig") as stream:
            observed = {r["installation"]: r for r in map(json.loads, stream) if "installation" in r}
        inventory = {r["application"]: r for r in gz(base / "evaluator-inventory.json.gz")}
        conflicts = gz(HERE.parent / "retrospective" / host / "reference-conflicts.json.gz")
        outcomes = []
        for conflict in conflicts:
            application = conflict["previous"]["application"]
            item = observed[application]
            fact = (item["product_code"].upper(), item["display_version"], item["display_name"], item["declared_publisher"])
            hashes = {f["content_sha256"] for f in inventory[application]["files"]}
            exact = [(b, m) for b in bundles for m in b["components"]
                     if (m["product_code"], m["version"], m["name"], m["publisher"]) == fact and m["sha256"] in hashes]
            bundle_matches = [b for b in bundles if (b["bundle_arp"]["ProductCode"].upper(), b["bundle_arp"]["DisplayVersion"],
                              b["bundle_arp"]["DisplayName"], b["bundle_arp"]["Publisher"]) == fact]
            outcome = {"application": application, "original_reference": conflict["previous"],
                       "signed_registration_reference": conflict["signed_registration"], "observed_product_code": fact[0],
                       "observed_display_version": fact[1], "observed_title": fact[2]}
            if len(exact) == 1 and not bundle_matches:
                b, m = exact[0]
                outcome.update(scope="embedded MSI registration", source_bundle_sha256=b["bundle_sha256"],
                               source_msi_sha256=m["sha256"], bundle_arp=b["bundle_arp"])
            else:
                outcome["scope"] = "unresolved"
            outcomes.append(outcome)
        hosts[host] = outcomes
    return hosts


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("setups", type=Path, help="local directory with the six SHA-256-named setup files")
    parser.add_argument("--pal", default="pal")
    parser.add_argument("--anchors", required=True)
    parser.add_argument("--cabextract", default="cabextract")
    parser.add_argument("--check-upstream", action="store_true", help="redownload and check the pinned original source indexes")
    parser.add_argument("--download", action="store_true", help="download the six bounded original setups")
    parser.add_argument("--record", type=Path, help="write receipts to a new file")
    args = parser.parse_args()
    sources = json.loads((HERE / "sources.json").read_bytes())
    if args.check_upstream or args.download:
        source_check(sources)
    if args.download:
        args.setups.mkdir(parents=True, exist_ok=True)
        for source in sources:
            content = fetch(source["url"], 40 * 1024**2)
            if hashlib.sha256(content).hexdigest() != source["sha256"]:
                raise ValueError("downloaded source digest differs")
            (args.setups / (source["sha256"] + ".exe")).write_bytes(content)
    bundles = [measure(r, args.setups, args.pal, args.anchors, args.cabextract) for r in sources]
    result = {"bundles": bundles, "registration_disagreements": adjudicate(bundles)}
    if args.record:
        with args.record.open("x") as output:
            output.write(json.dumps(result, indent=2, sort_keys=True) + "\n")
    elif json.loads((HERE / "results.json").read_bytes()) != result:
        raise ValueError("pinned adjudication receipts differ")
    for host, items in result["registration_disagreements"].items():
        print(host, len(items), [x["scope"] for x in items])
