import copy
import unittest

from apex.repeated_acceptance import SCHEMA, compare_repetitions
from tests.test_acceptance_comparison import report


def pairs_fixture():
    pairs = []
    for i in range(2):
        base, candidate = report(), report()
        base["model"] = "reference"
        candidate["model"] = "candidate"
        # Deliberately distinct illustrative timing observations, not real runs.
        base["cases"][0]["elapsed_s"] = i + 0.1
        candidate["cases"][0]["elapsed_s"] = i + 0.2
        pairs.append(dict(id=f"run-{i}", reference=base, candidate=candidate))
    return dict(schema=SCHEMA, pairs=pairs)


def mark_failed(value):
    value["cases"][0]["status"] = "FAIL"
    value["passed"] = 3
    value["success"] = False


class TestRepeatedAcceptance(unittest.TestCase):
    def setUp(self):
        self.data = pairs_fixture()

    def compare(self):
        return compare_repetitions(self.data)

    def test_complete_repetitions(self):
        result = self.compare()
        self.assertEqual(result["declared_pairs"], 2)
        self.assertEqual(result["case_observations"], 8)
        self.assertEqual(result["counts"]["equal"], 8)
        self.assertTrue(result["all_pairs_no_observed_regression"])
        self.assertTrue(result["candidate_all_cases_pass_every_pair"])
        for key in ("independence_verified", "runtime_qualification", "activation_authorized"):
            self.assertFalse(result[key])

    def test_gain_cannot_hide_regression(self):
        mark_failed(self.data["pairs"][0]["reference"])
        mark_failed(self.data["pairs"][1]["candidate"])
        result = self.compare()
        self.assertEqual(result["cases"]["arithmetic"]["improved"], 1)
        self.assertEqual(result["cases"]["arithmetic"]["regressed"], 1)
        self.assertFalse(result["all_pairs_no_observed_regression"])

    def test_equal_failures_not_acceptance(self):
        for pair in self.data["pairs"]:
            mark_failed(pair["reference"])
            mark_failed(pair["candidate"])
        result = self.compare()
        self.assertTrue(result["all_pairs_no_observed_regression"])
        self.assertFalse(result["candidate_all_cases_pass_every_pair"])

    def test_unknown_stops_positive_claim(self):
        val = self.data["pairs"][1]["candidate"]
        val.update(passed=0, success=False, cases=[
            dict(id="arithmetic", status="ERROR", elapsed_s=0.1)])
        result = self.compare()
        self.assertEqual(result["counts"]["unknown"], 4)
        self.assertFalse(result["all_pairs_no_observed_regression"])

    def test_duplicate_run_labels(self):
        self.data["pairs"][1]["id"] = self.data["pairs"][0]["id"]
        with self.assertRaises(ValueError):
            self.compare()

    def test_duplicate_report_even_with_annotation(self):
        self.data["pairs"][1]["candidate"] = copy.deepcopy(self.data["pairs"][0]["candidate"])
        self.data["pairs"][1]["candidate"]["note"] = "different annotation"
        self.data["pairs"][1]["candidate"]["cases"][0]["note"] = "different row annotation"
        with self.assertRaises(ValueError):
            self.compare()

    def test_changed_candidate_model(self):
        self.data["pairs"][1]["candidate"]["model"] = "different"
        with self.assertRaises(ValueError):
            self.compare()

    def test_changed_context_across_pairs(self):
        for role in ("reference", "candidate"):
            self.data["pairs"][1][role]["settings"]["context"] = 4096
        with self.assertRaises(ValueError):
            self.compare()

    def test_cross_backend_rejected(self):
        self.data["pairs"][0]["candidate"]["backend"] = "ollama"
        with self.assertRaises(ValueError):
            self.compare()

    def test_invalid_pair_bounds(self):
        for pairs in ([], self.data["pairs"][:1], self.data["pairs"] * 11):
            with self.subTest(length=len(pairs)), self.assertRaises(ValueError):
                compare_repetitions(dict(schema=SCHEMA, pairs=pairs))

    def test_declared_suite_must_be_fixed(self):
        self.data["pairs"][1]["reference"]["suite_sha256"] = "a"*64
        with self.assertRaises(ValueError):
            self.compare()

    def test_malformed_pair_rejected(self):
        self.data["pairs"][0]["extra"] = True
        with self.assertRaises(ValueError):
            self.compare()
