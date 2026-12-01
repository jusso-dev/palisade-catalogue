"""Validate the catalogue schema and every entry against its recorded vendor evidence."""
import json
import re
from collections import defaultdict
from pathlib import Path
from urllib.parse import urlsplit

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
    codes = {}
    for line in (root / "visual-studio" / "installers.jsonl").read_text(encoding="utf-8").splitlines():
        row = json.loads(line)
        entry_id = row["catalogue_id"]
        digest = row["sha256"]
        url = urlsplit(row["url"])
        if row["id"] != digest or digest in digests or entry_id in ledger:
            raise ValueError(f"{entry_id}: duplicate component evidence")
        digests.add(digest)
        if (url.scheme != "https" or url.hostname != "download.visualstudio.microsoft.com"
                or "/" + digest + "/" not in url.path or not url.path.lower().endswith(".msi")):
            raise ValueError(f"{entry_id}: expected a content-addressed Microsoft installer")
        if row["signer_cn"] != "Microsoft Corporation" or row["kind"] != "signed_installer" or row["size"] <= 0:
            raise ValueError(f"{entry_id}: invalid Microsoft signer or installer")
        for field in ("sha256", "signer_dn_sha256", "leaf_sha256", "leaf_tbs_sha256", "root_sha256"):
            if not re.fullmatch("[0-9a-f]{64}", row[field]):
                raise ValueError(f"{entry_id}: invalid {field}")
        if codes.setdefault(row["product_code"], entry_id) != entry_id:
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
            if entry["vendor"] != row["signer_cn"] or any(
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
    print(f"{product_count} WinGet product identities, {component_count} Microsoft component identities, "
          f"{advisory_count} advisory deny entries, {assessed} assessed")


if __name__ == "__main__":
    validate(Path(__file__).resolve().parent)
