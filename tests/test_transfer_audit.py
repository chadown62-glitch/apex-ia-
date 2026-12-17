from unittest import TestCase

from apex.research.transfer_audit import PairedScore, summarize_transfer


class TestTransferAudit(TestCase):
    def test_paired_results(self):
        r = summarize_transfer([PairedScore("a", .5, .75), PairedScore("b", .75, .5), PairedScore("c", .5, .5)])
        self.assertEqual((r.cases, r.improved, r.regressed, r.unchanged), (3, 1, 1, 1))
        self.assertEqual(r.mean_delta, 0)
        self.assertEqual(r.worst_delta, -.25)

    def test_duplicates(self):
        with self.assertRaises(ValueError):
            summarize_transfer([PairedScore("a", 0, 1), PairedScore("a", 0, 1)])

    def test_empty(self):
        with self.assertRaises(ValueError):
            summarize_transfer([])

    def test_invalid_scores(self):
        for x in (-1, 2, float("nan"), float("inf")):
            with self.subTest(x=x), self.assertRaises(ValueError):
                summarize_transfer([PairedScore("a", x, 1)])

    def test_blank_case_id(self):
        with self.assertRaises(ValueError):
            summarize_transfer([PairedScore(" ", 0, 1)])

    def test_missing_expected_case(self):
        with self.assertRaises(ValueError):
            summarize_transfer([PairedScore("a", 0, 1)], expected_case_ids=["a", "b"])
