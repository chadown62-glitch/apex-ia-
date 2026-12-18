import copy
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from apex.qualification_register_report import load_report, render_text


def fixture():
    scope = {"build": "commit-fixture", "environment": "test-pc", "model": "fixture-model"}
    return {
        "schema": "apex.qualification-register-input.v1",
        "scope": scope,
        "entries": [
            {"proposal": "APEX-RD-008", "scope": dict(scope), "result": "real_pass",
             "evidence_ref": "fixture-ref", "reviewed": True},
            {"proposal": "APEX-RD-009", "scope": dict(scope), "result": "simulated",
             "evidence_ref": "fixture", "reviewed": False},
            {"proposal": "APEX-RD-001", "scope": dict(scope), "result": "real_fail",
             "evidence_ref": "fixture", "reviewed": False},
        ],
    }


class RegisterReportTests(unittest.TestCase):
    def test_exact_status_counts(self):
        report = load_report(fixture())
        self.assertEqual(report["counts_all"]["reviewed_real_pass"], 1)
        self.assertEqual(report["counts_all"]["not_run"], 47)
        self.assertEqual(report["counts_all"]["real_fail"], 1)
        self.assertEqual(report["counts_all"]["simulated"], 1)
        self.assertEqual(sum(report["counts_first_batch"].values()), 25)
        self.assertEqual(len(report["observations"]), 50)
        self.assertEqual(len(report["first_batch_remaining"]), 24)
        self.assertFalse(report["production_qualified"])
        self.assertFalse(report["release_authorized"])

    def test_empty_never_qualifies(self):
        data = fixture()
        data["entries"] = []
        report = load_report(data)
        self.assertEqual(report["counts_all"]["not_run"], 50)
        self.assertEqual(report["counts_first_batch"]["not_run"], 25)
        self.assertFalse(report["production_qualified"])

    def test_deterministic_order(self):
        data = fixture()
        a = load_report(data)
        data["entries"].reverse()
        self.assertEqual(a, load_report(data))

    def test_scope_mismatch(self):
        data = fixture()
        data["entries"][0]["scope"]["build"] = "other"
        with self.assertRaises(ValueError):
            load_report(data)

    def test_duplicate_proposal(self):
        data = fixture()
        data["entries"].append(copy.deepcopy(data["entries"][0]))
        with self.assertRaises(ValueError):
            load_report(data)

    def test_simulation_cannot_be_reviewed_pass(self):
        data = fixture()
        data["entries"][1]["reviewed"] = True
        with self.assertRaises(ValueError):
            load_report(data)

    def test_unreviewed_real_pass_kept_separate(self):
        data = fixture()
        data["entries"][0]["reviewed"] = False
        report = load_report(data)
        self.assertEqual(report["counts_all"]["real_pass"], 1)
        self.assertEqual(report["declared_reviewed_real_pass_total"], 0)

    def test_extra_fields_refused(self):
        data = fixture()
        data["entries"][0]["unexpected"] = True
        with self.assertRaises(ValueError):
            load_report(data)

    def test_unknown_status_refused(self):
        data = fixture()
        data["entries"][0]["result"] = "maybe"
        with self.assertRaises(ValueError):
            load_report(data)

    def test_terminal_control_in_label_rejected(self):
        data = fixture()
        data["scope"]["build"] = "bad\x1b[2J"
        with self.assertRaises(ValueError):
            load_report(data)

    def test_terminal_control_in_reference_rejected(self):
        data = fixture()
        data["entries"][0]["evidence_ref"] = "bad\nreference"
        with self.assertRaises(ValueError):
            load_report(data)

    def test_render_explicit_status(self):
        text = render_text(load_report(fixture()))
        self.assertIn("declared evidence only", text)
        self.assertIn("Production qualification: NOT ESTABLISHED", text)
        self.assertIn("First batch: 1/25", text)


class RegisterReportCLITests(unittest.TestCase):
    def run_cli(self, value=None, *, raw=None, mode="json"):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "register.json"
            path.write_text(raw if raw is not None else json.dumps(value), encoding="utf-8")
            return subprocess.run([sys.executable, "-m", "scripts.report_qualification",
                                   str(path), "--format", mode],
                                  capture_output=True, encoding="utf-8", timeout=10)

    def test_json_and_nonqualifying_exit_success(self):
        data = fixture()
        data["entries"] = []
        result = self.run_cli(data)
        self.assertEqual(result.returncode, 0)
        self.assertFalse(json.loads(result.stdout)["production_qualified"])

    def test_text(self):
        result = self.run_cli(fixture(), mode="text")
        self.assertEqual(result.returncode, 0)
        self.assertIn("First batch: 1/25", result.stdout)

    def test_duplicate_json_key(self):
        self.assertEqual(self.run_cli(raw='{"schema": 1, "schema": 2}').returncode, 2)

    def test_oversized_input(self):
        self.assertEqual(self.run_cli(raw="x"*65537).returncode, 2)

    def test_unicode_text(self):
        data = fixture()
        data["scope"]["model"] = "模型"
        for row in data["entries"]:
            row["scope"]["model"] = data["scope"]["model"]
        result = self.run_cli(data, mode="text")
        self.assertEqual(result.returncode, 0)
        self.assertIn("模型", result.stdout)
