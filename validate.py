"""Validate the catalogue schema and every entry against its recorded vendor evidence."""
import json
import re
from pathlib import Path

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
    entries = []
    ledger = {}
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
    for path in sorted((root / "entries").glob("*/*")):
        entry = read_yaml(path)
        entry_id = entry["id"]
        if path.name != entry_id + ".yaml" or path.parent.name != entry["category"]:
            raise ValueError(f"{path}: filename or category mismatch")
        row = ledger.pop(entry_id)
        identifier = expected_identity(row)
        if entry["identification"] != identifier or row["manifest_url"] not in entry["references"]:
            raise ValueError(f"{entry_id}: catalogue fields differ from evidence")
        key = json.dumps(identifier, sort_keys=True).casefold()
        if key in keys:
            raise ValueError(f"{entry_id}: ambiguous identity")
        keys.add(key)
        if entry.get("unassessed", False):
            if "risk" in entry or "business_value" in entry:
                raise ValueError(f"{entry_id}: unassessed entries cannot have ratings")
        elif "risk" not in entry or "business_value" not in entry:
            raise ValueError(f"{entry_id}: reviewed entries require both ratings")
        entries.append(entry)
    if ledger or not entries:
        raise ValueError("entries and evidence must be nonempty and correspond one to one")
    header = read_yaml(root / "catalogue.yaml")
    schema = json.loads((root / "schema" / "catalogue.schema.json").read_text(encoding="utf-8"))
    Draft202012Validator.check_schema(schema)
    Draft202012Validator(schema).validate({**header, "entries": entries})
    assessed = sum(not entry.get("unassessed", False) for entry in entries)
    print(f"{len(entries)} identity entries verified against ledger, {assessed} assessed")


if __name__ == "__main__":
    validate(Path(__file__).resolve().parent)
