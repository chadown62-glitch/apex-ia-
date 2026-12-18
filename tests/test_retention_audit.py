import unittest

from apex.repeated_acceptance import compare_repetitions
from tests.test_repeated_acceptance import mark_failed, pairs_fixture


class TestRetentionAudit(unittest.TestCase):
    def setUp(self):
        self.data = pairs_fixture()

    def audit(self):
        return compare_repetitions(self.data)["retention"]

    def test_retention_complete(self):
        result = self.audit()
        self.assertEqual(result["counts"]["baseline_pass"], 8)
        self.assertEqual(result["counts"]["retained_pass"], 8)
        self.assertEqual(result["retention_fraction_of_known_baseline_passes"], 1.0)
        self.assertEqual(result["status"], "NO_OBSERVED_LOSS")
        self.assertFalse(result["catastrophic_forgetting_verified"])

    def test_loss_counts_even_with_gain(self):
        mark_failed(self.data["pairs"][0]["reference"])
        mark_failed(self.data["pairs"][1]["candidate"])
        result = self.audit()
        self.assertEqual(result["counts"]["baseline_pass"], 7)
        self.assertEqual(result["counts"]["retained_pass"], 6)
        self.assertEqual(result["counts"]["lost_pass"], 1)
        self.assertEqual(result["counts"]["new_pass"], 1)
        self.assertEqual(result["retention_fraction_of_known_baseline_passes"], 6/7)
        self.assertEqual(result["status"], "OBSERVED_LOSS")

    def test_failures_never_count_as_retained(self):
        for pair in self.data["pairs"]:
            mark_failed(pair["reference"])
            mark_failed(pair["candidate"])
        result = self.audit()
        self.assertEqual(result["counts"]["stable_fail"], 2)
        self.assertEqual(result["counts"]["retained_pass"], 6)
        self.assertEqual(result["counts"]["baseline_pass"], 6)

    def test_unknown_after_pass_has_no_fraction(self):
        candidate = self.data["pairs"][1]["candidate"]
        candidate.update(passed=0, success=False, cases=[
            {"id": "arithmetic", "status": "ERROR", "elapsed_s": 0.1}])
        result = self.audit()
        self.assertEqual(result["counts"]["unknown_after_pass"], 4)
        self.assertIsNone(result["retention_fraction_of_known_baseline_passes"])
        self.assertEqual(result["status"], "UNKNOWN")

    def test_unknown_baseline_never_counts_as_new_pass(self):
        reference = self.data["pairs"][1]["reference"]
        reference.update(passed=0, success=False, cases=[
            {"id": "arithmetic", "status": "ERROR", "elapsed_s": 0.1}])
        result = self.audit()
        self.assertEqual(result["counts"]["baseline_unknown"], 4)
        self.assertEqual(result["counts"]["new_pass"], 0)
        self.assertEqual(result["status"], "UNKNOWN")

    def test_no_baseline_pass_is_unknown(self):
        for pair in self.data["pairs"]:
            ref = pair["reference"]
            for row in ref["cases"]:
                row["status"] = "FAIL"
            ref.update(passed=0, success=False)
        result = self.audit()
        self.assertEqual(result["counts"]["baseline_pass"], 0)
        self.assertEqual(result["counts"]["new_pass"], 8)
        self.assertIsNone(result["retention_fraction_of_known_baseline_passes"])
        self.assertEqual(result["status"], "UNKNOWN")

    def test_per_case_conservation(self):
        mark_failed(self.data["pairs"][0]["reference"])
        mark_failed(self.data["pairs"][1]["candidate"])
        result = self.audit()
        for case, row in result["cases"].items():
            with self.subTest(case=case):
                self.assertEqual(row["baseline_pass"] + row["baseline_fail"]
                                 + row["baseline_unknown"], 2)
                self.assertEqual(row["baseline_pass"], row["retained_pass"]
                                 + row["lost_pass"] + row["unknown_after_pass"])
                self.assertEqual(row["baseline_fail"], row["new_pass"]
                                 + row["stable_fail"] + row["unknown_after_fail"])

    def test_loss_beats_unknown(self):
        mark_failed(self.data["pairs"][0]["candidate"])
        candidate = self.data["pairs"][1]["candidate"]
        candidate.update(passed=0, success=False, cases=[
            {"id": "arithmetic", "status": "ERROR", "elapsed_s": 0.1}])
        result = self.audit()
        self.assertEqual(result["status"], "OBSERVED_LOSS")
        self.assertIsNone(result["retention_fraction_of_known_baseline_passes"])
