"""Exercise evidence boundaries against the archived 3.11.9 development-libraries registration."""
import copy
import gzip
import json
import runpy
import unittest
from pathlib import Path


SURVEY = Path(__file__).resolve().parents[1]
CAPTURE = SURVEY.parent / "pilot/native/development/x64"
APPLICATION = "arp:03dac8c5d51567ade257c782cc6838439417d93dfc8ccd12ba6046e1abc520c8"
derive = runpy.run_path(str(SURVEY / "registrations.py"))["run"]


class EvidenceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with gzip.open(CAPTURE / "observations.jsonl.gz", "rt", encoding="utf-8-sig") as stream:
            cls.registration = next(row for row in map(json.loads, stream) if row.get("installation") == APPLICATION)
        with gzip.open(CAPTURE / "evaluator-inventory.json.gz", "rt", encoding="utf-8-sig") as stream:
            cls.observation = next(row for row in json.load(stream) if row["application"] == APPLICATION)

    def test_signed_exact_registration_can_label_and_witness(self):
        observation = copy.deepcopy(self.observation)
        self.assertNotIn("signature_valid", observation["files"][0]["installer"]["value"])
        labels, witnessed = derive([self.registration], [observation], [])
        self.assertEqual((len(labels), witnessed), (1, 1))
        self.assertIn("5d58aff1c85c3ea957ffc3a40335d6c5e53358d6db5816c80d6e4e5fc4c635ca", labels[0]["source"])
        self.assertIs(observation["files"][0]["installer"]["value"]["signature_valid"], True)

    def test_existing_signature_failure_remains_authoritative(self):
        observation = copy.deepcopy(self.observation)
        installer = observation["files"][0]["installer"]["value"]
        installer["signature_valid"] = False
        self.assertEqual(derive([], [observation], []), ([], 0))
        self.assertIs(installer["signature_valid"], False)

    def test_uncorroborated_bytes_and_registration_remain_unknown(self):
        observation = copy.deepcopy(self.observation)
        observation["files"][0]["content_sha256"] = "0" * 64
        for field in ("product_code", "display_name", "display_version", "declared_publisher"):
            with self.subTest(field=field):
                registration = dict(self.registration, **{field: "different"})
                self.assertEqual(derive([registration], [observation], []), ([], 0))
        self.assertNotIn("signature_valid", observation["files"][0]["installer"]["value"])

    def test_conflicting_identity_for_known_bytes_is_rejected(self):
        observation = copy.deepcopy(self.observation)
        observation["files"][0]["installer"]["value"]["product_code"] = "{00000000-0000-0000-0000-000000000000}"
        with self.assertRaisesRegex(ValueError, "captured identity"):
            derive([], [observation], [])


if __name__ == "__main__":
    unittest.main()
