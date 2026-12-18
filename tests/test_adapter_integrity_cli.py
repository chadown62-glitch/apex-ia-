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
from tests.test_adapter_compatibility import metadata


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
        self.base_metadata = root / "base.json"
        self.adapter_metadata = root / "adapter-metadata.json"
        base, adapter = metadata(p, candidate)
        self.base_metadata.write_text(json.dumps(base), encoding="utf-8")
        self.adapter_metadata.write_text(json.dumps(adapter), encoding="utf-8")

    def run_cli(self, budget=1024, artifact=None, extra=()):
        completed = subprocess.run(
            [sys.executable, "-m", "scripts.verify_adapter", str(self.plan),
             str(self.candidate), str(artifact or self.artifact),
             "--max-bytes", str(budget), *extra], capture_output=True, text=True, timeout=10)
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

    def compatibility_args(self):
        return ("--base-metadata", str(self.base_metadata),
                "--adapter-metadata", str(self.adapter_metadata))

    def test_declared_compatibility(self):
        code, result = self.run_cli(extra=self.compatibility_args())
        self.assertEqual(code, 0)
        self.assertEqual(result["compatibility"]["declared_compatibility"], "DECLARED_MATCH")
        self.assertFalse(result["compatibility"]["runtime_compatibility_verified"])

    def test_unknown_compatibility_not_success(self):
        data = json.loads(self.base_metadata.read_text(encoding="utf-8"))
        data.pop("revision_sha256")
        self.base_metadata.write_text(json.dumps(data), encoding="utf-8")
        code, result = self.run_cli(extra=self.compatibility_args())
        self.assertEqual(code, 1)
        self.assertEqual(result["compatibility"]["declared_compatibility"], "UNKNOWN")

    def test_mismatched_metadata_not_success(self):
        data = json.loads(self.adapter_metadata.read_text(encoding="utf-8"))
        data["rank"] = 16
        self.adapter_metadata.write_text(json.dumps(data), encoding="utf-8")
        code, result = self.run_cli(extra=self.compatibility_args())
        self.assertEqual(code, 1)
        self.assertEqual(result["compatibility"]["declared_compatibility"], "MISMATCH")

    def test_matching_metadata_cannot_override_bad_digest(self):
        self.artifact.write_bytes(b"modified")
        code, result = self.run_cli(extra=self.compatibility_args())
        self.assertEqual(code, 1)
        self.assertFalse(result["digest_matches"])

    def test_both_metadata_files_required(self):
        self.assertEqual(self.run_cli(extra=self.compatibility_args()[:2])[0], 2)
