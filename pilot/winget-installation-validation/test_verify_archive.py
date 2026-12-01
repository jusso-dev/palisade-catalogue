"""Check that internally intact archives cannot misattribute a sampled receipt."""

import gzip
import hashlib
import json
import runpy
import shutil
import tempfile
import unittest
from pathlib import Path


PILOT = Path(__file__).resolve().parent
verify = runpy.run_path(str(PILOT / "verify-archive.py"))["verify"]


class ReceiptReferenceTest(unittest.TestCase):
    def test_another_installations_reference_is_rejected(self):
        cohort = PILOT / "extended" / "two-checks-held-out"
        fields = {
            "labelled-sample-200.jsonl.gz": [
                "completed_install_reference", "installer_manifest", "package",
            ],
            "receipts.jsonl.gz": ["install_check_url", "check_url", "manifest_url"],
        }
        for file, columns in fields.items():
            for column in columns:
                with self.subTest(file=file, column=column):
                    with tempfile.TemporaryDirectory() as directory:
                        copy = Path(directory) / cohort.name
                        shutil.copytree(cohort, copy)
                        with gzip.open(cohort / file) as stream:
                            rows = [json.loads(line) for line in stream]
                        rows[0][column] = next(
                            row[column] for row in rows if row[column] != rows[0][column]
                        )
                        raw = "".join(json.dumps(row) + "\n" for row in rows).encode()
                        compressed = gzip.compress(raw, mtime=0)
                        (copy / file).write_bytes(compressed)
                        summary = json.loads((cohort / "summary.json").read_bytes())
                        summary["artifacts"][file] = {
                            "compressed_sha256": hashlib.sha256(compressed).hexdigest(),
                            "uncompressed_sha256": hashlib.sha256(raw).hexdigest(),
                        }
                        (copy / "summary.json").write_text(json.dumps(summary))
                        with self.assertRaisesRegex(ValueError, "reference|manifest|sample"):
                            verify(copy)


if __name__ == "__main__":
    unittest.main()
