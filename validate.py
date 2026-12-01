"""Validate the catalogue schema and every entry against its recorded vendor evidence."""
import json
import re
from collections import defaultdict
from pathlib import Path
from urllib.parse import unquote, urlsplit

import yaml
from jsonschema import Draft202012Validator


class UniqueKeysLoader(yaml.SafeLoader):
    """Refuse duplicate YAML keys before schema validation."""

    def construct_mapping(self, node, deep=False):
        result = {}
        for key, value in node.value:
            name = self.construct_object(key, deep=deep)
            if name in result:
                raise ValueError(f"duplicate YAML key {name}")
            result[name] = self.construct_object(value, deep=deep)
        return result


def read_yaml(path):
    return yaml.load(path.read_text(encoding="utf-8"), Loader=UniqueKeysLoader)


def expected_identity(row):
    signer = row["signer_cn"]
    if row["kind"] == "signed_installer":
        for key in ("product_code", "upgrade_code"):
            if not re.fullmatch(r"\{[\da-fA-F]{8}(?:-[\da-fA-F]{4}){3}-[\da-fA-F]{12}\}", row[key]):
                raise ValueError(f"invalid {key}")
        return {"installers": [{"upgrade_codes": [row["upgrade_code"]], "publisher": signer}]}
    if row["kind"] == "signed_package":
        if not row["pfn"] or "_" not in row["pfn"]:
            raise ValueError("missing package family name")
        return {"packages": [{"pfn": row["pfn"], "publisher": signer}]}
    if row["kind"] == "signed_executable" and row["product_name"].strip():
        return {"signers": [{"publisher": signer, "tbs_hash": row["leaf_tbs_sha256"]}],
                "products": [row["product_name"]]}
    raise ValueError("unsupported identity")


def sdk_releases(root):
    directory = root / "windows-sdk"
    sources = json.loads((directory / "sources.json").read_text())["bundles"]
    rows = [json.loads(line) for line in (directory / "installers.jsonl").read_text().splitlines()]
    counts = defaultdict(int)
    packages = set()
    for row in rows:
        digest = row["bundle_sha256"]
        source = sources[digest]
        url = urlsplit(row["url"])
        setup = urlsplit(source["url"])
        release = re.fullmatch(r"(/download/pr/[0-9a-f-]{36}/).+/winsdksetup[.]exe", setup.path)
        if (setup.scheme != "https" or setup.netloc != "download.visualstudio.microsoft.com"
                or not re.fullmatch(r"[0-9a-f]{64}", digest) or not release
                or url.scheme != "https" or url.netloc != setup.netloc
                or not url.path.startswith(release[1]) or not url.path.lower().endswith(".msi")
                or not 0 < row["size"] <= 4 * 1024 * 1024
                or unquote(url.path.rsplit("/", 1)[-1]).casefold()
                != row["filename"].rsplit("/", 1)[-1].casefold()):
            raise ValueError("SDK payload and bootstrapper must belong to the same Microsoft release")
        if (row["root_sha256"] != "df545bf919a2439c36983b54cdfc903dfa4f37d3996d8d84b4c31eec6f3c163e"
                or row["signer_cn"] not in {"Microsoft Corporation", "Microsoft Windows Kits Publisher"}
                or not re.fullmatch(r"[0-9a-f]{40}", row["payload_sha1"])
                or not row["bundle_package"] or (digest, row["bundle_package"]) in packages):
            raise ValueError("invalid or duplicate Microsoft SDK registration evidence")
        if row["catalogue_id"] != "com.microsoft.windowssdk.msi-" + row["upgrade_code"].strip("{}").lower():
            raise ValueError("invalid SDK component ID")
        packages.add((digest, row["bundle_package"]))
        counts[digest] += 1
    if counts != {digest: source["retained_files"] for digest, source in sources.items()}:
        raise ValueError("SDK bundle evidence counts differ")
    return rows


def dotnet_releases(root):
    directory = root / "dotnet-runtime"
    source = json.loads((directory / "sources.json").read_text())
    if not re.fullmatch(r"https://raw\.githubusercontent\.com/dotnet/core/[0-9a-f]{40}/release-notes/10\.0/releases\.json", source["metadata_url"]):
        raise ValueError("expected pinned .NET release metadata")
    bundles = {b["sha256"]: b for b in source["bundles"]}
    if {b["rid"] for b in bundles.values()} != {"win-arm64", "win-x64", "win-x86"} or len(bundles) != 3:
        raise ValueError("incomplete Windows runtime cohort")
    for digest, bundle in bundles.items():
        expected = f"https://builds.dotnet.microsoft.com/dotnet/Runtime/{source['release']}/dotnet-runtime-{source['release']}-{bundle['rid']}.exe"
        if (bundle["url"] != expected or not re.fullmatch("[0-9a-f]{64}", digest)
                or not re.fullmatch("[0-9a-f]{128}", bundle["sha512"]) or not 0 < bundle["size"] <= 32 * 1024**2):
            raise ValueError("unverified .NET runtime source")
    rows = [json.loads(line) for line in (directory / "installers.jsonl").read_text().splitlines()]
    packages = set()
    for row in rows:
        bundle = bundles[row["bundle_sha256"]]
        key = (bundle["rid"], row["bundle_package"])
        if (key in packages or row["rid"] != bundle["rid"] or row["url"] != bundle["url"]
                or row["signer_cn"] != ".NET" or row["root_sha256"] != "847df6a78497943f27fc72eb93f9a637320a02b561d0a91b09e87a7807ed7c61"
                or row["catalogue_id"] != "com.microsoft.dotnet.msi-" + row["upgrade_code"].strip("{}").lower()):
            raise ValueError("invalid .NET MSI component evidence")
        packages.add(key)
    return rows


def cpython_releases(root):
    directory = root / "cpython-windows"
    sources = json.loads((directory / "sources.json").read_text())["bundles"]
    counts = defaultdict(int)
    for digest, source in sources.items():
        v = source["release"]
        suffix = {"arm64": "-arm64", "x64": "-amd64", "x86": ""}[source["arch"]]
        if (digest != source["sha256"] or not re.fullmatch("[0-9a-f]{64}", digest)
                or not re.fullmatch(r"3[.][0-9]+[.][0-9]+", v)
                or source["url"] != f"https://www.python.org/ftp/python/{v}/python-{v}{suffix}.exe"
                or source["signer_cn"] != "Python Software Foundation"
                or not 0 < source["size"] <= 42 * 1024**2):
            raise ValueError("invalid CPython Windows setup reference")
    rows = [json.loads(line) for line in (directory / "installers.jsonl").read_text().splitlines()]
    for row in rows:
        references = row["bundles"]
        if (not references or any(not members for members in references.values())
                or row["url"] != sources[min(references)]["url"] or row["signer_cn"] != "Python Software Foundation"
                or row["manufacturer"] != row["signer_cn"]
                or row["catalogue_id"] != "org.python.cpython.msi-" + row["upgrade_code"].strip("{}").lower()):
            raise ValueError("invalid CPython component registration evidence")
        for digest in references:
            if digest not in sources:
                raise ValueError("unknown CPython source bundle")
            counts[digest] += 1
    if counts != {digest: source["retained"] for digest, source in sources.items()}:
        raise ValueError("CPython release evidence count differs")
    return rows


def visual_studio_dotnet_releases(root):
    directory = root / "dotnet-visual-studio"
    source = json.loads((directory / "sources.json").read_text())
    rows = [json.loads(line) for line in (directory / "installers.jsonl").read_text().splitlines()]
    prior = [json.loads(line) for line in (directory / "existing-identities.jsonl").read_text().splitlines()]
    known = {row["sha256"] for row in rows}
    excluded = set(source["excluded"])
    explained = {row["sha256"] for row in prior}
    if (known & excluded or len(known) != len(rows) or len(known | excluded) != source["selected_files"]
            or not explained <= excluded or len(explained) != len(prior)
            or len(rows) != source["retained_files"] or len(rows) > source["signed_files"]
            or len({row["catalogue_id"] for row in rows}) != source["new_identities"]
            or sum(row["size"] for row in rows) > source["downloaded_bytes"]
            or not 0 < source["downloaded_bytes"] <= 2 * 1024**3):
        raise ValueError("incomplete or over-budget Visual Studio .NET survey")
    for row in [*rows, *prior]:
        url = urlsplit(row["url"])
        if (url.scheme != "https" or url.netloc != "download.visualstudio.microsoft.com"
                or not re.fullmatch(r"/download/pr/[a-f0-9-]{36}/" + row["sha256"] + r"/[^/]+[.]msi", url.path, re.I)
                or not 0 < row["size"] <= 32 * 1024**2 or not 0 < row["discovery_size"] <= 32 * 1024**2
                or row["arch"] not in ("x86", "x64") or row["signer_cn"] != ".NET"
                or row["manufacturer"] != "Microsoft Corporation"
                or row["root_sha256"] != "847df6a78497943f27fc72eb93f9a637320a02b561d0a91b09e87a7807ed7c61"
                or row["signer_dn_sha256"] != "52286aab935b8c94604c8547a1c5095fb230ad726d683cde57bc1742c15f1c4f"):
            raise ValueError("invalid .NET MSI registration or signing evidence")
        if row["sha256"] in explained:
            path, = (root / "entries").glob("*/" + row["catalogue_id"] + ".yaml")
            identity = read_yaml(path)["identification"]
            if (row["installer_product"] not in identity.get("products", [])
                    or {"publisher": row["signer_cn"], "tbs_hash": row["leaf_tbs_sha256"]} not in identity.get("signers", [])):
                raise ValueError("prior catalogue identity does not describe these vendor bytes")
        elif row["catalogue_id"] != "com.microsoft.dotnet.msi-" + row["upgrade_code"].strip("{}").lower():
            raise ValueError("invalid .NET component ID")
    return rows


def server_kit_releases(root):
    directory = root / "windows-server-kits"
    bundles = {b["sha256"]: b for b in json.loads((directory / "sources.json").read_text())["bundles"]}
    totals = json.loads((directory / "survey-totals.json").read_text())
    new = [json.loads(line) for line in (directory / "installers.jsonl").read_text().splitlines()]
    prior = [json.loads(line) for line in (directory / "existing-identities.jsonl").read_text().splitlines()]
    excluded = [json.loads(line) for line in (directory / "exclusions.jsonl").read_text().splitlines()]
    if (len(bundles) != 6 or len(new) != totals["new_files"] or len(prior) != totals["existing_files"]
            or len({row["catalogue_id"] for row in new}) != totals["new_identities"]):
        raise ValueError("incomplete Windows Server kit release cohort")
    memberships = [(r["bundle_sha256"], r["bundle_package"]) for r in excluded]
    for r in [*new, *prior]:
        if (r["signer_cn"] not in {"Microsoft Corporation", "Microsoft Windows Kits Publisher"}
                or r["root_sha256"] != "df545bf919a2439c36983b54cdfc903dfa4f37d3996d8d84b4c31eec6f3c163e"
                or not r["manufacturer"].strip() or not re.fullmatch("[a-f0-9]{40}", r["payload_sha1"])
                or not 0 < r["size"] <= 4 * 1024**2 or not r["memberships"]):
            raise ValueError("invalid Windows kit signing or registration fields")
        for member in r["memberships"]:
            bundle = urlsplit(bundles[member["bundle_sha256"]]["url"])
            url = urlsplit(member["url"])
            if (url.scheme != "https" or url.netloc != "download.microsoft.com" or bundle.netloc != url.netloc
                    or not url.path.startswith(bundle.path.rsplit("/", 1)[0] + "/") or not url.path.lower().endswith(".msi")):
                raise ValueError("Windows kit MSI and signed bootstrapper release differ")
            memberships.append((member["bundle_sha256"], member["bundle_package"]))
    if len(set(memberships)) != len(memberships) or len(memberships) != totals["individual_package_references"]:
        raise ValueError("missing or repeated Windows kit registration")
    for row in new:
        if row["catalogue_id"] != "com.microsoft.windowskit.msi-" + row["upgrade_code"].strip("{}").lower():
            raise ValueError("invalid Windows kit installer identity")
    for row in prior:
        if not list((root / "entries").glob("*/" + row["catalogue_id"] + ".yaml")):
            raise ValueError("missing existing Windows kit identity")
    return new


def validate(root):
    schema = json.loads((root / "schema" / "catalogue.schema.json").read_text(encoding="utf-8"))
    factors = set(schema["$defs"]["RiskFactors"]["properties"])
    entries = []
    ledger = {}
    advisories = {}
    keys = set()
    for line in (root / "evidence.jsonl").read_text(encoding="utf-8").splitlines():
        row = json.loads(line)
        entry_id = row["catalogue_id"]
        if entry_id in ledger:
            raise ValueError(f"duplicate evidence for {entry_id}")
        if not re.fullmatch(r"https://raw\.githubusercontent\.com/microsoft/winget-pkgs/[0-9a-f]{40}/manifests/.+\.installer\.yaml", row["manifest_url"]):
            raise ValueError(f"{entry_id}: invalid source commit")
        if not row["url"].startswith("https://") or row["size"] <= 0 or not row["signer_cn"].strip():
            raise ValueError(f"{entry_id}: incomplete evidence")
        for field in ("sha256", "manifest_sha256", "signer_dn_sha256", "leaf_sha256", "leaf_tbs_sha256", "root_sha256"):
            if not re.fullmatch("[0-9a-f]{64}", row[field]):
                raise ValueError(f"{entry_id}: invalid {field}")
        ledger[entry_id] = row
    components = defaultdict(list)
    digests = set()
    codes = {row["product_code"].upper(): entry for entry, row in ledger.items() if row.get("product_code")}
    vs_rows = [json.loads(line) for line in
               (root / "visual-studio" / "installers.jsonl").read_text(encoding="utf-8").splitlines()]
    for row in vs_rows:
        url = urlsplit(row["url"])
        if (url.scheme != "https" or url.hostname != "download.visualstudio.microsoft.com"
                or "/" + row["sha256"] + "/" not in url.path or not url.path.lower().endswith(".msi")
                or row["signer_cn"] != "Microsoft Corporation"):
            raise ValueError("expected a content-addressed Microsoft Visual Studio installer")
    sdk_rows = sdk_releases(root)
    cohort = {r["sha256"] for r in vs_rows if r["size"] <= 1024**2} | {r["sha256"] for r in sdk_rows}
    manufacturers = json.loads((root / "registration-fields/manufacturers.json").read_text())
    if not manufacturers or any(not name.strip() or not hashes for name, hashes in manufacturers.items()):
        raise ValueError("missing signed MSI manufacturer evidence")
    measured = [digest for values in manufacturers.values() for digest in values]
    if len(set(measured)) != len(measured) or not set(measured) <= cohort:
        raise ValueError("duplicate or out-of-cohort MSI manufacturer evidence")
    python_rows = cpython_releases(root)
    python_count = len({row["catalogue_id"] for row in python_rows})
    for row in [*vs_rows, *sdk_rows, *dotnet_releases(root), *python_rows, *visual_studio_dotnet_releases(root), *server_kit_releases(root)]:
        entry_id = row["catalogue_id"]
        digest = row["sha256"]
        if row["id"] != digest or digest in digests or entry_id in ledger:
            raise ValueError(f"{entry_id}: duplicate component evidence")
        digests.add(digest)
        if row["kind"] != "signed_installer" or row["size"] <= 0:
            raise ValueError(f"{entry_id}: invalid Microsoft signer or installer")
        for field in ("sha256", "signer_dn_sha256", "leaf_sha256", "leaf_tbs_sha256", "root_sha256"):
            if not re.fullmatch("[0-9a-f]{64}", row[field]):
                raise ValueError(f"{entry_id}: invalid {field}")
        if codes.setdefault(row["product_code"].upper(), entry_id) != entry_id:
            raise ValueError(f"{entry_id}: ambiguous component ProductCode")
        components[entry_id].append(row)
    for line in (root / "advisories" / "deny-hashes.jsonl").read_text(encoding="utf-8").splitlines():
        row = json.loads(line)
        entry_id = row["catalogue_id"]
        if entry_id in advisories or entry_id in ledger or entry_id in components:
            raise ValueError(f"{entry_id}: duplicate advisory identity")
        if row["evidence_type"] != "published_whole_file_sha256" or not re.fullmatch("[0-9a-f]{64}", row["sha256"]):
            raise ValueError(f"{entry_id}: invalid advisory digest")
        if not row["source"].startswith("https://") or not row["publication"].strip():
            raise ValueError(f"{entry_id}: missing published source")
        if row["sha256"] in digests or any(sample["sha256"] == row["sha256"] for sample in ledger.values()):
            raise ValueError(f"{entry_id}: advisory overlaps a vendor release")
        advisories[entry_id] = row
    product_count = len(ledger)
    component_count = len(components)
    advisory_count = len(advisories)
    for path in sorted((root / "entries").glob("*/*")):
        entry = read_yaml(path)
        entry_id = entry["id"]
        if path.name != entry_id + ".yaml" or path.parent.name != entry["category"]:
            raise ValueError(f"{path}: filename or category mismatch")
        if entry_id in advisories:
            advisory = advisories.pop(entry_id)
            identifier = {"deny_hashes": [advisory["sha256"]]}
            reference = advisory["source"]
            if entry["category"] != "known_malicious" or entry.get("recommended_rules") != ["deny_hash"]:
                raise ValueError(f"{entry_id}: malicious digest requires an optional exact-hash deny")
        elif entry_id in components:
            releases = components.pop(entry_id)
            row = releases[0]
            identifier = expected_identity(row)
            reference = row["url"]
            vendor = "Microsoft Corporation" if entry_id.startswith("com.microsoft.dotnet.msi-") else row["signer_cn"]
            if entry["vendor"] != vendor or any(
                expected_identity(item) != identifier
                or item["installer_product"].strip().casefold() != entry["name"].strip().casefold()
                for item in releases
            ):
                raise ValueError(f"{entry_id}: installer product mismatch")
        else:
            row = ledger.pop(entry_id)
            identifier = expected_identity(row)
            reference = row["manifest_url"]
        if entry["identification"] != identifier or reference not in entry["references"]:
            raise ValueError(f"{entry_id}: catalogue fields differ from evidence")
        key = json.dumps(identifier, sort_keys=True).casefold()
        if key in keys:
            raise ValueError(f"{entry_id}: ambiguous identity")
        keys.add(key)
        if entry.get("unassessed", False):
            if "risk" in entry or "business_value" in entry:
                raise ValueError(f"{entry_id}: unassessed entries cannot have ratings")
        else:
            if set(entry.get("risk", {})) != factors or "business_value" not in entry:
                raise ValueError(f"{entry_id}: reviewed entries require every factor and business value")
            if not entry.get("last_reviewed") or not entry.get("notes") or len(entry["references"]) < 2:
                raise ValueError(f"{entry_id}: ratings require a review date, scope and supporting sources")
        entries.append(entry)
    if ledger or advisories or components or not entries:
        raise ValueError("entries and evidence must be nonempty and correspond one to one")
    header = read_yaml(root / "catalogue.yaml")
    Draft202012Validator.check_schema(schema)
    Draft202012Validator(schema).validate({**header, "entries": entries})
    assessed = sum(not entry.get("unassessed", False) for entry in entries)
    print(f"{product_count} WinGet product identities, {component_count - python_count} Microsoft component identities, "
          f"{python_count} CPython component identities, "
          f"{advisory_count} advisory deny entries, {assessed} assessed")


if __name__ == "__main__":
    validate(Path(__file__).resolve().parent)
