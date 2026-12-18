import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


class ReviewCLI(unittest.TestCase):
    def run_review(self, reference, candidate, *extra):
        return subprocess.run([sys.executable, "-m", "scripts.review_text", str(reference), str(candidate),
                               "--required-line", "Overview", "--required-line", "Evidence", *extra],
                              capture_output=True, text=True, timeout=10,
                              cwd=Path(__file__).resolve().parents[1])

    def test_pass_preserves_files(self):
        with tempfile.TemporaryDirectory() as tmp:
            a, b = Path(tmp)/"a.txt", Path(tmp)/"b.txt"
            a.write_bytes(b"Overview\nprivate baseline")
            b.write_bytes(b"Overview\nEvidence\nprivate candidate")
            original = (a.read_bytes(), b.read_bytes())
            result = self.run_review(a, b)
            self.assertEqual(result.returncode, 0)
            report = json.loads(result.stdout)
            self.assertTrue(report["candidate_evaluated"])
            self.assertEqual(report["retained_sha256"], report["candidate_sha256"])
            self.assertNotIn("private", result.stdout)
            self.assertEqual((a.read_bytes(), b.read_bytes()), original)

    def test_regression_returns_failure(self):
        with tempfile.TemporaryDirectory() as tmp:
            a, b = Path(tmp)/"a.txt", Path(tmp)/"b.txt"
            a.write_text("Overview", encoding="utf-8")
            b.write_text("Evidence", encoding="utf-8")
            result = self.run_review(a, b)
            self.assertEqual(result.returncode, 1)
            report = json.loads(result.stdout)
            self.assertEqual(report["retained_sha256"], report["reference_sha256"])

    def test_invalid_input(self):
        with tempfile.TemporaryDirectory() as tmp:
            a, b = Path(tmp)/"a.txt", Path(tmp)/"b.txt"
            a.write_text("Overview", encoding="utf-8")
            for raw in (b"\xff", b"x"*400001):
                b.write_bytes(raw)
                result = self.run_review(a, b)
                self.assertEqual(result.returncode, 2)
                self.assertEqual(json.loads(result.stdout), {"error": "invalid document or review plan"})

    def test_missing_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            a, b = Path(tmp)/"a.txt", Path(tmp)/"missing.txt"
            a.write_text("Overview", encoding="utf-8")
            self.assertEqual(self.run_review(a, b).returncode, 2)
