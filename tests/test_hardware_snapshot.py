import json
import subprocess
import sys
import unittest
from unittest.mock import patch

from apex.hardware_snapshot import _linux_memory, _parse_nvidia, _memory, assess_budget, snapshot


class TestHardware(unittest.TestCase):
    def test_linux(self):
        value = _linux_memory("MemTotal: 16384 kB\nMemAvailable: 8192 kB")
        self.assertEqual(value["available_bytes"]["value"], 8192 * 1024)

    def test_missing_available(self):
        self.assertEqual(_linux_memory("MemTotal: 1024 kB")["available_bytes"]["status"], "unknown")

    def test_invalid_linux(self):
        for text in ("MemTotal: 10 MB", "MemTotal: 10 kB\nMemTotal: 12 kB"):
            with self.assertRaises(ValueError):
                _linux_memory(text)

    def test_nvidia(self):
        devices = _parse_nvidia("1, 8192, 1024\n0, 4096, 2048")
        self.assertEqual(devices[0]["index"], 0)
        self.assertEqual(devices[1]["available_bytes"]["value"], 1024 * 1024**2)

    def test_nvidia_bad(self):
        for value in ("", "0, 100, 101", "0, N/A, 20", "0, 1, 0\n0, 1, 0"):
            with self.subTest(value=value), self.assertRaises(ValueError):
                _parse_nvidia(value)

    def test_budget(self):
        ram = _memory(1000, 500)
        self.assertEqual(assess_budget(ram, required_bytes=400, margin_bytes=100), "WITHIN_SNAPSHOT")
        self.assertEqual(assess_budget(ram, required_bytes=401, margin_bytes=100), "EXCEEDS_SNAPSHOT")
        self.assertEqual(assess_budget(_memory(None, None), required_bytes=1, margin_bytes=0), "UNKNOWN")
        with self.assertRaises(ValueError):
            assess_budget(ram, required_bytes=True, margin_bytes=0)

    @patch("apex.hardware_snapshot._nvidia_inventory")
    def test_no_gpu_probe_by_default(self, query):
        report = snapshot()
        self.assertEqual(report["nvidia_devices"]["status"], "unknown")
        query.assert_not_called()

    @patch("apex.hardware_snapshot.shutil.which", return_value=None)
    def test_missing_nvidia(self, _):
        self.assertEqual(snapshot(include_nvidia=True)["nvidia_devices"]["status"], "unknown")

    @patch("apex.hardware_snapshot.shutil.which", return_value="/fixture/nvidia-smi")
    @patch("apex.hardware_snapshot.subprocess.run", side_effect=subprocess.TimeoutExpired("fixture", 5))
    def test_timeout_unknown(self, _run, _which):
        self.assertEqual(snapshot(include_nvidia=True)["nvidia_devices"]["status"], "unknown")

    def test_cli(self):
        response = subprocess.run([sys.executable, "-m", "scripts.hardware_snapshot"],
                                  capture_output=True, text=True, timeout=10)
        self.assertEqual(response.returncode, 0)
        self.assertEqual(json.loads(response.stdout)["schema"], "apex.hardware-snapshot.v1")
