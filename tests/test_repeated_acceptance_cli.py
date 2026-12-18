import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from tests.test_repeated_acceptance import mark_failed, pairs_fixture


class TestRepeatedAcceptanceCLI(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name) / "pairs.json"

    def run_cli(self, value=None, *, raw=None):
        self.path.write_text(raw if raw is not None else json.dumps(value), encoding="utf-8")
        result = subprocess.run([sys.executable, "-m", "scripts.compare_repeated_acceptance",
                                 str(self.path)], capture_output=True, text=True, timeout=10)
        self.assertEqual(result.stderr, "")
        return result.returncode, json.loads(result.stdout)

    def test_success(self):
        code, result = self.run_cli(pairs_fixture())
        self.assertEqual(code, 0)
        self.assertFalse(result["activation_authorized"])

    def test_regression(self):
        data = pairs_fixture()
        mark_failed(data["pairs"][1]["candidate"])
        code, result = self.run_cli(data)
        self.assertEqual(code, 1)
        self.assertEqual(result["counts"]["regressed"], 1)

    def test_bad_json(self):
        self.assertEqual(self.run_cli(raw='{"schema": 1, "schema": 2}')[0], 2)

    def test_over_limit(self):
        self.assertEqual(self.run_cli(raw="x"*65537)[0], 2)

    def test_equal_failure_nonzero(self):
        data = pairs_fixture()
        for pair in data["pairs"]:
            mark_failed(pair["reference"])
            mark_failed(pair["candidate"])
        self.assertEqual(self.run_cli(data)[0], 1)
