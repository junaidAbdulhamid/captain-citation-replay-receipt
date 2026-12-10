import copy
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from receipt import evaluate

ROOT = Path(__file__).resolve().parent
DEMO = json.loads((ROOT / "demo.json").read_text(encoding="utf-8"))


class ReceiptTest(unittest.TestCase):
    def setUp(self):
        self.data = copy.deepcopy(DEMO)
        self.c = self.data["citations"][0]
        self.s = self.c["source"]

    def first(self):
        return evaluate(self.data)["citations"][0]

    def test_fixture(self):
        report = evaluate(self.data)
        self.assertEqual(report["overall"], "BLOCK")
        self.assertEqual(report["counts"], {"PASS": 2, "BLOCK": 2, "REVIEW": 1})

    def test_stale_exact_quote_blocks(self):
        self.assertEqual(evaluate(self.data)["citations"][1]["reason"], "wrong_revision_for_mode")

    def test_historical_replay_passes(self):
        self.assertEqual(evaluate(self.data)["citations"][2]["status"], "PASS")

    def test_identical_quote_wrong_file_blocks(self):
        self.assertEqual(evaluate(self.data)["citations"][4]["reason"], "wrong_source_identity")

    def test_path_must_also_match(self):
        self.s["path"] = "museum/drafts/visit.txt"
        self.assertEqual(self.first()["reason"], "wrong_source_identity")

    def test_unknown_revision_reviews(self):
        self.s["revision"] = "r3"
        self.assertEqual(self.first()["reason"], "unknown_source_revision")

    def test_missing_revision_reviews(self):
        self.s["revision"] = None
        self.assertEqual(self.first()["reason"], "missing_source_revision")

    def test_snapshot_not_in_manifest_reviews(self):
        self.c.update(mode="snapshot", snapshot_revision="r3")
        self.assertEqual(self.first()["reason"], "expected_revision_unavailable")

    def test_missing_target_reviews(self):
        self.c["expected_document_id"] = "missing"
        self.assertEqual(self.first()["reason"], "target_not_in_manifest")

    def test_correct_text_wrong_line_blocks(self):
        self.s["start_line"] = 1
        self.assertEqual(self.first()["reason"], "quote_does_not_match_at_line")

    def test_partial_line_blocks(self):
        self.s["quote_lines"] = ["The observatory closes"]
        self.assertEqual(self.first()["reason"], "quote_does_not_match_at_line")

    def test_beyond_end_blocks(self):
        self.s["start_line"] = 3
        self.assertEqual(self.first()["reason"], "quote_does_not_match_at_line")

    def test_boolean_line_rejected(self):
        self.s["start_line"] = True
        with self.assertRaisesRegex(ValueError, "positive integer"):
            evaluate(self.data)

    def test_live_override_rejected(self):
        self.c["snapshot_revision"] = "r1"
        with self.assertRaisesRegex(ValueError, "null snapshot"):
            evaluate(self.data)

    def test_duplicate_citation_rejected(self):
        self.data["citations"].append(self.c)
        with self.assertRaisesRegex(ValueError, "duplicate citation"):
            evaluate(self.data)

    def cli(self, file):
        return subprocess.run([sys.executable, str(ROOT / "receipt.py"), str(file)],
                              check=False, capture_output=True, text=True)

    def test_cli_fixture(self):
        first, second = self.cli(ROOT / "demo.json"), self.cli(ROOT / "demo.json")
        self.assertEqual(first.returncode, 1)
        self.assertEqual(first.stdout, second.stdout)
        self.assertEqual(json.loads(first.stdout)["overall"], "BLOCK")

    def test_cli_pass(self):
        self.data["citations"] = [self.c]
        with tempfile.TemporaryDirectory() as directory:
            file = Path(directory) / "valid.json"
            file.write_text(json.dumps(self.data), encoding="utf-8")
            run = self.cli(file)
        self.assertEqual(run.returncode, 0)
        self.assertEqual(json.loads(run.stdout)["overall"], "PASS")

    def test_cli_rejects_duplicate_json_keys(self):
        with tempfile.TemporaryDirectory() as directory:
            file = Path(directory) / "invalid.json"
            file.write_text('{"documents": [], "documents": []}', encoding="utf-8")
            run = self.cli(file)
        self.assertEqual(run.returncode, 2)
        self.assertEqual(run.stdout, "")
        self.assertIn("duplicate JSON key", run.stderr)


if __name__ == "__main__":
    unittest.main()
