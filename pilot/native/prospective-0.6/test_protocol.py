"""Regression controls use historical registration evidence only."""
import json
import runpy
import unittest
from pathlib import Path


HERE = Path(__file__).resolve().parent
api = runpy.run_path(str(HERE / "prepare.py"))


class Protocol(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.index = api["source_index"]()
        adjudication = api["ROOT"] / "dotnet-visual-studio/adjudication/results.json"
        cls.runtime = json.loads(adjudication.read_bytes())["registration_disagreements"]["held-out-windows-2022"][0]

    def test_signed_component_and_outer_bundle_have_distinct_labels(self):
        proof = self.runtime
        obs = {"source": "uninstall_registry", "windows_installer": True, "product_code": proof["observed_product_code"],
               "display_name": proof["observed_title"], "display_version": proof["observed_display_version"],
               "declared_publisher": "Microsoft Corporation"}
        self.assertEqual({r["entry"] for r in api["evidence"](obs, self.index)}, {proof["signed_registration_reference"]["entry"]})
        bundle = proof["bundle_arp"]
        obs.update(windows_installer=False, product_code=bundle["ProductCode"], display_version=bundle["DisplayVersion"])
        self.assertEqual({r["entry"] for r in api["evidence"](obs, self.index)}, {proof["original_reference"]["entry"]})
        obs["windows_installer"] = True
        self.assertEqual(api["evidence"](obs, self.index), [])

    def test_conflicting_or_unavailable_product_code_has_no_name_only_fallback(self):
        proof = self.runtime
        obs = {"source": "uninstall_registry", "windows_installer": True, "product_code": "",
               "display_name": proof["observed_title"], "display_version": proof["observed_display_version"],
               "declared_publisher": "Microsoft Corporation"}
        self.assertEqual(api["evidence"](obs, self.index), [])
        obs.update(product_code=proof["observed_product_code"], declared_publisher="Different publisher")
        self.assertEqual(api["evidence"](obs, self.index), [])

    def test_previous_image_and_repeat_attempt_ineligible(self):
        revision = "e" * 40
        base = {"catalogue_commit": revision, "inspector_commit": api["INSPECTOR_REVISION"],
                "collector_sha256": api["COLLECTOR"], "inspector_sha256": "a"*64, "inventory_sha256": "b"*64,
                "public_trust_anchors": 1, "run_attempt": "1"}
        for device in ("gha/win22/20261123.376.1/x64", "gha/win22/20261123.376.2/x64", "gha/win25/20261125.1.0/x64"):
            with self.subTest(device=device), self.assertRaises(ValueError):
                api["gate"]({**base, "device": device}, revision)
        api["gate"]({**base, "device": "gha/win22/20261201.1.0/x64"}, revision)
        with self.assertRaises(ValueError):
            api["gate"]({**base, "device": "gha/win22/20261201.1.0/x64", "run_attempt": "2"}, revision)


if __name__ == "__main__":
    unittest.main()
