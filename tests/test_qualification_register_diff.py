import copy
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from apex.qualification_register_diff import compare_registers
from tests.test_qualification_register_report import fixture


def pairs():
    before = fixture()
    after = copy.deepcopy(before)
    after["scope"]["build"] = "next-build"
    for row in after["entries"]:
        row["scope"]["build"] = "next-build"
    return before, after


class ComparisonTests(unittest.TestCase):
    def test_equal_declarations_do_not_authorize(self):
        before, after = pairs()
        result = compare_registers(before, after)
        self.assertEqual(result["counts"]["unchanged"], 50)
        self.assertEqual(result["new_declared_failures"], 0)
        self.assertFalse(result["production_qualified"])
        self.assertFalse(result["release_authorized"])
        self.assertEqual(len(result["transitions"]), 50)

    def test_missing_pass_is_loss_not_measured_regression(self):
        before, after = pairs()
        after["entries"].pop(0)
        result = compare_registers(before, after)
        row = next(r for r in result["transitions"] if r["proposal"] == "APEX-RD-008")
        self.assertEqual(row["before"], "reviewed_real_pass")
        self.assertEqual(row["after"], "not_run")
        self.assertIsNone(row["after_evidence_ref"])
        self.assertEqual(result["counts"]["declared_reviewed_pass_lost"], 1)
        self.assertEqual(result["first_batch_reviewed_pass_losses"], 1)
        self.assertIn("not authenticated evidence or measured regressions", result["note"])

    def test_gain_not_authorization(self):
        before, after = pairs()
        after["entries"][1].update(result="real_pass", reviewed=True)
        result = compare_registers(before, after)
        self.assertEqual(result["counts"]["declared_reviewed_pass_gained"], 1)
        self.assertFalse(result["release_authorized"])

    def test_real_failure_from_pass_counts_both(self):
        before, after = pairs()
        after["entries"][0].update(result="real_fail", reviewed=False)
        result = compare_registers(before, after)
        self.assertEqual(result["new_declared_failures"], 1)
        self.assertEqual(result["counts"]["declared_reviewed_pass_lost"], 1)

    def test_unreviewed_real_pass_not_gain(self):
        before, after = pairs()
        after["entries"][1].update(result="real_pass", reviewed=False)
        result = compare_registers(before, after)
        self.assertEqual(result["counts"]["other_status_change"], 1)
        self.assertEqual(result["counts"]["declared_reviewed_pass_gained"], 0)

    def test_model_mismatch(self):
        before, after = pairs()
        after["scope"]["model"] = "another-model"
        for row in after["entries"]:
            row["scope"]["model"] = "another-model"
        with self.assertRaises(ValueError):
            compare_registers(before, after)

    def test_environment_mismatch(self):
        before, after = pairs()
        after["scope"]["environment"] = "different-pc"
        for row in after["entries"]:
            row["scope"]["environment"] = "different-pc"
        with self.assertRaises(ValueError):
            compare_registers(before, after)

    def test_same_build_refused(self):
        before, _ = pairs()
        with self.assertRaises(ValueError):
            compare_registers(before, before)

    def test_invalid_input_not_compared(self):
        before, after = pairs()
        after["entries"].append(copy.deepcopy(after["entries"][0]))
        with self.assertRaises(ValueError):
            compare_registers(before, after)

    def test_references_preserved_without_verification(self):
        before, after = pairs()
        after["entries"][0]["evidence_ref"] = "new-ref"
        result = compare_registers(before, after)
        row = next(r for r in result["transitions"] if r["proposal"] == "APEX-RD-008")
        self.assertEqual(row["category"], "unchanged")
        self.assertEqual(row["before_evidence_ref"], "fixture-ref")
        self.assertEqual(row["after_evidence_ref"], "new-ref")

    def test_reviewed_pass_with_changed_evidence_is_visible(self):
        # E146 (#49 finding): same status, different evidence must surface in the summary.
        before, after = pairs()
        after["entries"][0]["evidence_ref"] = "a-completely-different-run"
        result = compare_registers(before, after)
        row = next(r for r in result["transitions"] if r["proposal"] == "APEX-RD-008")
        self.assertEqual(row["category"], "unchanged")
        self.assertTrue(row["evidence_ref_changed"])
        self.assertEqual(result["counts"]["unchanged"], 50)
        self.assertEqual(result["unchanged_status_evidence_changed"], 1)
        self.assertEqual(result["reviewed_pass_evidence_changed"], 1)
        self.assertEqual(result["schema"], "apex.qualification-register-diff.v2")
        self.assertFalse(result["release_authorized"])

    def test_identical_evidence_not_flagged(self):
        result = compare_registers(*pairs())
        self.assertFalse(any(row["evidence_ref_changed"] for row in result["transitions"]))
        self.assertEqual(result["unchanged_status_evidence_changed"], 0)
        self.assertEqual(result["reviewed_pass_evidence_changed"], 0)

    def test_status_change_counted_once_not_as_evidence_change(self):
        # A loss already shows in its own category; the evidence counters only
        # describe rows whose declared status is unchanged.
        before, after = pairs()
        after["entries"].pop(0)
        result = compare_registers(before, after)
        row = next(r for r in result["transitions"] if r["proposal"] == "APEX-RD-008")
        self.assertTrue(row["evidence_ref_changed"])
        self.assertEqual(result["counts"]["declared_reviewed_pass_lost"], 1)
        self.assertEqual(result["unchanged_status_evidence_changed"], 0)
        self.assertEqual(result["reviewed_pass_evidence_changed"], 0)

    def test_empty_and_deterministic(self):
        before, after = pairs()
        before["entries"] = []
        expected = compare_registers(before, after)
        after["entries"].reverse()
        self.assertEqual(expected, compare_registers(before, after))
        self.assertEqual(sum(expected["counts"].values()), 50)


class ComparisonCLITests(unittest.TestCase):
    def run_cli(self, before, after):
        with tempfile.TemporaryDirectory() as folder:
            a, b = Path(folder) / "before.json", Path(folder) / "after.json"
            a.write_text(json.dumps(before), encoding="utf-8")
            b.write_text(json.dumps(after), encoding="utf-8")
            return subprocess.run([sys.executable, "-m", "scripts.compare_qualification_registers",
                                   str(a), str(b)], capture_output=True, encoding="utf-8", timeout=10)

    def test_valid(self):
        result = self.run_cli(*pairs())
        self.assertEqual(result.returncode, 0)
        self.assertFalse(json.loads(result.stdout)["release_authorized"])

    def test_incomparable(self):
        before, _ = pairs()
        result = self.run_cli(before, before)
        self.assertEqual(result.returncode, 2)
        self.assertIn("error", json.loads(result.stdout))
