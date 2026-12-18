import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from apex.hardware_snapshot import _memory
from apex.qualification_receipt import hardware_available, make_receipt
from apex.qualification_register import Scope
from tests.test_acceptance_comparison import report


def hardware():
    return {"schema": "apex.hardware-snapshot.v1", "ram": _memory(16384, 8192),
            "nvidia_devices": {"status": "real", "value": [
                {"index": 0, **_memory(8192, 4096)}, {"index": 1, **_memory(8192, 4096)}]}}


class ReceiptTests(unittest.TestCase):
    def test_receipt(self):
        value = make_receipt(Scope("build", "pc", "test/model"), report(), hardware(), gpu_index=0)
        self.assertTrue(value["ready_for_manual_review"])
        self.assertFalse(value["production_qualified"])
        self.assertEqual(value["vram_available_bytes"], 4096)
        self.assertEqual(len(value["hardware_sha256"]), 64)

    def test_wrong_model(self):
        with self.assertRaises(ValueError):
            make_receipt(Scope("build", "pc", "different"), report(), hardware())

    def test_failure_not_ready(self):
        value = make_receipt(Scope("build", "pc", "test/model"), report("wrong"), hardware())
        self.assertFalse(value["ready_for_manual_review"])

    def test_unknown_gpu(self):
        value = make_receipt(Scope("build", "pc", "test/model"), report(), hardware(), gpu_index=2)
        self.assertFalse(value["ready_for_manual_review"])
        self.assertIsNone(value["vram_available_bytes"])

    def test_no_summing(self):
        self.assertEqual(hardware_available(hardware(), 0), (8192, 4096))

    def test_bad_reading(self):
        data = hardware()
        data["ram"]["available_bytes"]["value"] = 20000
        self.assertIsNone(hardware_available(data, 0)[0])
        data["nvidia_devices"]["value"].append(data["nvidia_devices"]["value"][0])
        self.assertIsNone(hardware_available(data, 0)[1])

    def test_bad_gpu_index(self):
        with self.assertRaises(ValueError):
            hardware_available(hardware(), True)

    def test_cli(self):
        with tempfile.TemporaryDirectory() as folder:
            a, h = Path(folder)/"acceptance.json", Path(folder)/"hardware.json"
            a.write_text(json.dumps(report()), encoding="utf-8")
            h.write_text(json.dumps(hardware()), encoding="utf-8")
            result = subprocess.run([sys.executable, "-m", "scripts.qualification_receipt",
                                     str(a), str(h), "--build", "test-build", "--environment", "fixture",
                                     "--model", "test/model", "--gpu-index", "0"],
                                    capture_output=True, text=True, timeout=10)
            self.assertEqual(result.returncode, 0)
            self.assertFalse(json.loads(result.stdout)["production_qualified"])
