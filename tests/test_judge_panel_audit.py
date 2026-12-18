import json
import subprocess
import sys
import tempfile
import unittest
from dataclasses import asdict
from pathlib import Path

from apex.judge_panel_audit import audit_panel
from apex.judge_qualification import JudgeLabel, JudgeRequirement
from tests.test_judge_qualification import LABELS, REQ, PERFECT


class TestPanelAudit(unittest.TestCase):
    def test_correct_agreement_not_authority(self):
        result = audit_panel(LABELS, REQ, {"A": PERFECT, "B": PERFECT})
        self.assertEqual(result["pairwise"][0]["counts"]["agree_correct"], 4)
        self.assertTrue(result["all_declared_requirements_met"])
        self.assertFalse(result["production_qualified"])
        self.assertFalse(result["action_authorized"])
        self.assertFalse(result["independence_verified"])

    def test_agreement_on_wrong_answer_not_correctness(self):
        wrong = dict(PERFECT, c=True)
        result = audit_panel(LABELS, REQ, {"A": wrong, "B": wrong})
        self.assertEqual(result["pairwise"][0]["counts"]["agree_incorrect"], 1)
        self.assertFalse(result["all_declared_requirements_met"])

    def test_disagree(self):
        result = audit_panel(LABELS, REQ, {"A": PERFECT, "B": dict(PERFECT, a=False)})
        self.assertEqual(result["pairwise"][0]["counts"]["disagree"], 1)

    def test_unknown_not_agreement(self):
        result = audit_panel(LABELS, REQ, {"A": dict(PERFECT, a=None), "B": {}})
        self.assertEqual(result["pairwise"][0]["counts"]["unknown"], 4)
        self.assertFalse(result["all_declared_requirements_met"])

    def test_deterministic_order_and_coverage(self):
        first = audit_panel(LABELS, REQ, {"C": PERFECT, "B": PERFECT, "A": PERFECT})
        other = audit_panel(LABELS, REQ, {"A": PERFECT, "C": PERFECT, "B": PERFECT})
        self.assertEqual(first, other)
        self.assertEqual(len(first["pairwise"]), 3)
        for pair in first["pairwise"]:
            self.assertEqual(sum(pair["counts"].values()), 4)

    def test_domains_separate(self):
        labels = LABELS + (JudgeLabel("e", "extraction", True),
                           JudgeLabel("f", "extraction", False))
        requirements = REQ + (JudgeRequirement("extraction", 1, 1, 0, 10000),)
        first = dict(PERFECT, e=True, f=False)
        second = dict(first, e=False)
        result = audit_panel(labels, requirements, {"A": first, "B": second})
        pair = result["pairwise"][0]
        self.assertEqual(pair["domains"]["math"]["agree_correct"], 4)
        self.assertEqual(pair["domains"]["extraction"]["disagree"], 1)

    def test_bounds_and_names(self):
        for predictions in ({}, {"A": PERFECT}, {str(i): PERFECT for i in range(9)},
                            {"": PERFECT, "B": PERFECT}):
            with self.subTest(count=len(predictions)), self.assertRaises(ValueError):
                audit_panel(LABELS, REQ, predictions)

    def test_bad_prediction(self):
        with self.assertRaises(ValueError):
            audit_panel(LABELS, REQ, {"A": dict(PERFECT, a=1), "B": PERFECT})

    def test_extra_case_refused(self):
        with self.assertRaises(ValueError):
            audit_panel(LABELS, REQ, {"A": dict(PERFECT, extra=True), "B": PERFECT})


class TestPanelCLI(unittest.TestCase):
    def run_cli(self, value=None, *, raw=None):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "panel.json"
            path.write_text(raw if raw is not None else json.dumps(value), encoding="utf-8")
            result = subprocess.run([sys.executable, "-m", "scripts.audit_judge_panel",
                                     str(path)], capture_output=True, text=True, timeout=10)
        self.assertEqual(result.stderr, "")
        return result.returncode, json.loads(result.stdout)

    def fixture(self):
        return {"schema": "apex.judge-panel-input.v1", "labels": [asdict(x) for x in LABELS],
                "requirements": [asdict(x) for x in REQ],
                "predictions": {"A": PERFECT, "B": PERFECT}}

    def test_cli_success(self):
        code, result = self.run_cli(self.fixture())
        self.assertEqual(code, 0)
        self.assertFalse(result["action_authorized"])

    def test_cli_false_accept(self):
        value = self.fixture()
        value["predictions"]["B"] = dict(PERFECT, c=True)
        self.assertEqual(self.run_cli(value)[0], 1)

    def test_cli_invalid(self):
        self.assertEqual(self.run_cli(raw='{"schema":1,"schema":2}')[0], 2)

    def test_cli_bounded(self):
        self.assertEqual(self.run_cli(raw="x"*65537)[0], 2)
