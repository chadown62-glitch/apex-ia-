import unittest

from apex.memory_context import ContextItem, ContextSelection
from apex.memory_recall_eval import RecallExpectation, evaluate_recall
from tests.test_memory_context import record, select
from apex.memory.model import VerificationStatus


def expect(case, relevant=(), forbidden=()):
    return RecallExpectation(case, frozenset(relevant), frozenset(forbidden))


def selection(*ids):
    return ContextSelection("CANDIDATES" if ids else "ABSTAIN",
                            tuple(ContextItem(i, "private text", "fixture", ()) for i in ids), 0)


class RecallEvaluationTests(unittest.TestCase):
    def test_exact_and_abstention(self):
        rows = (expect("a", ["r"]), expect("b", forbidden=["z"]))
        report = evaluate_recall(rows, {"a": selection("r"), "b": selection()})
        self.assertTrue(report["all_cases_exact"])
        self.assertEqual(report["abstention_accuracy"], 1)
        self.assertEqual(report["recall_all_expected"], 1)
        self.assertNotIn("private text", str(report))

    def test_forbidden_extra(self):
        report = evaluate_recall((expect("a", ["r"], ["z"]),), {"a": selection("r", "z")})
        self.assertFalse(report["all_cases_exact"])
        self.assertEqual(report["counts"]["forbidden_retrieved"], 1)
        self.assertEqual(report["precision_observed"], .5)

    def test_missing_is_unknown_not_abstention(self):
        report = evaluate_recall((expect("a"),), {})
        self.assertEqual(report["counts"]["unknown_cases"], 1)
        self.assertEqual(report["abstention_accuracy"], 0)

    def test_ambiguous_snapshot_is_unknown(self):
        report = evaluate_recall((expect("a"),), {"a": ContextSelection("AMBIGUOUS_SNAPSHOT", (), 0)})
        self.assertFalse(report["all_cases_exact"])

    def test_duplicate_ids(self):
        with self.assertRaises(ValueError):
            evaluate_recall((expect("a"),), {"a": selection("r", "r")})

    def test_label_overlap(self):
        with self.assertRaises(ValueError):
            expect("a", ["x"], ["x"])

    def test_end_to_end_selection(self):
        current = record()
        foreign = record(domain="other")
        unverified = record(verification_status=VerificationStatus.UNCERTAIN)
        rows = (expect("present", [current.id], [foreign.id, unverified.id]),
                expect("absent", forbidden=[foreign.id]))
        observed = {"present": select([current, foreign, unverified]),
                    "absent": select([current, foreign, unverified], query="unmatched")}
        result = evaluate_recall(rows, observed)
        self.assertTrue(result["all_cases_exact"])
        self.assertEqual(result["counts"]["forbidden_retrieved"], 0)
