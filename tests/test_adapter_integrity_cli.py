import hashlib
import json
import subprocess
import sys
import tempfile
import unittest
from dataclasses import asdict
from pathlib import Path

from apex.adapter_manifest import AdapterCandidate
from tests.test_adapter_manifest import plan


class TestAdapterIntegrityCLI(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        root = Path(self.temp.name)
        self.plan = root / "plan.json"
        self.candidate = root / "candidate.json"
        self.artifact = root / "adapter.bin"
        data = b"fixture adapter bytes"
        p = plan()
        candidate = AdapterCandidate(p.fingerprint, hashlib.sha256(data).hexdigest(),
                                     p.base_revision_sha)
        self.plan.write_text(json.dumps(asdict(p)), encoding="utf-8")
        self.candidate.write_text(json.dumps(asdict(candidate)), encoding="utf-8")
        self.artifact.write_bytes(data)

    def run_cli(self, budget=1024, artifact=None):
        completed = subprocess.run(
            [sys.executable, "-m", "scripts.verify_adapter", str(self.plan),
             str(self.candidate), str(artifact or self.artifact),
             "--max-bytes", str(budget)], capture_output=True, text=True, timeout=10)
        self.assertEqual(completed.stderr, "")
        return completed.returncode, json.loads(completed.stdout)

    def test_success_and_no_activation(self):
        code, result = self.run_cli(self.artifact.stat().st_size)
        self.assertEqual(code, 0)
        self.assertTrue(result["digest_matches"])
        self.assertFalse(result["activation_authorized"])

    def test_modified_artifact(self):
        self.artifact.write_bytes(b"modified adapter")
        code, result = self.run_cli()
        self.assertEqual(code, 1)
        self.assertFalse(result["digest_matches"])

    def test_over_budget(self):
        self.assertEqual(self.run_cli(1)[0], 2)

    def test_invalid_budget(self):
        self.assertEqual(self.run_cli(0)[0], 2)

    def test_empty_artifact(self):
        self.artifact.write_bytes(b"")
        self.assertEqual(self.run_cli()[0], 2)

    def test_duplicate_metadata_key(self):
        self.plan.write_text('{"rank": 8, "rank": 16}', encoding="utf-8")
        self.assertEqual(self.run_cli()[0], 2)

    def test_oversized_metadata(self):
        self.candidate.write_bytes(b"x" * 65537)
        self.assertEqual(self.run_cli()[0], 2)

    def test_directory_refused(self):
        self.assertEqual(self.run_cli(artifact=self.artifact.parent)[0], 2)

    def test_mismatched_metadata(self):
        candidate = json.loads(self.candidate.read_text(encoding="utf-8"))
        candidate["plan_sha"] = "f"*64
        self.candidate.write_text(json.dumps(candidate), encoding="utf-8")
        self.assertEqual(self.run_cli()[0], 2)
