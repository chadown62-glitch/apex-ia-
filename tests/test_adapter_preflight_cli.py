import json
import subprocess
import sys
import tempfile
import unittest
from dataclasses import asdict
from pathlib import Path

from scripts.adapter_preflight import CORPUS_LIMIT
from tests.test_corpus_preflight import setup
from tests.test_qualification_receipt import hardware


class TestAdapterPreflightCLI(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.paths = [Path(self.temp.name) / name for name in ("plan.json", "corpus.json", "hardware.json")]
        split, plan = setup()
        for path, data in zip(self.paths, (asdict(plan), asdict(split), hardware())):
            path.write_text(json.dumps(data), encoding="utf-8")

    def run_cli(self, gpu=0, ram=7000):
        result = subprocess.run(
            [sys.executable, "-m", "scripts.adapter_preflight", *map(str, self.paths),
             "--gpu-index", str(gpu), "--ram-estimate-bytes", str(ram),
             "--vram-estimate-bytes", "3000", "--ram-margin-bytes", "1000",
             "--vram-margin-bytes", "1000"],
            capture_output=True, text=True, timeout=10)
        return result.returncode, json.loads(result.stdout), result.stderr

    def test_valid_plan_remains_non_authorizing(self):
        code, report, err = self.run_cli()
        self.assertEqual((code, err), (0, ""))
        self.assertTrue(report["within_declared_snapshot_budgets"])
        self.assertFalse(report["training_authorized"])
        self.assertNotIn("question", str(report))

    def test_unknown_and_exceeded_budget(self):
        for gpu, ram in ((99, 7000), (0, 9000)):
            with self.subTest(gpu=gpu, ram=ram):
                code, report, _ = self.run_cli(gpu, ram)
                self.assertEqual(code, 1)
                self.assertFalse(report["within_declared_snapshot_budgets"])

    def test_modified_corpus_rejected_without_leaking_content(self):
        corpus = json.loads(self.paths[1].read_text())
        corpus["train"][0]["answer"] = "private fixture change"
        self.paths[1].write_text(json.dumps(corpus), encoding="utf-8")
        code, report, err = self.run_cli()
        self.assertEqual((code, err), (2, ""))
        self.assertNotIn("private fixture", str(report))

    def test_duplicate_keys_rejected(self):
        for index in (0, 1):
            with self.subTest(index=index):
                path = self.paths[index]
                original = path.read_text()
                path.write_text('{"duplicate": 1, "duplicate": 2}', encoding="utf-8")
                self.assertEqual(self.run_cli()[0], 2)
                path.write_text(original, encoding="utf-8")

    def test_oversize_corpus_rejected(self):
        self.paths[1].write_bytes(b" " * (CORPUS_LIMIT + 1))
        self.assertEqual(self.run_cli()[0], 2)

    def test_wrong_shapes_rejected(self):
        self.paths[1].write_text('{"train": {}, "validation": [], "test": []}', encoding="utf-8")
        self.assertEqual(self.run_cli()[0], 2)
