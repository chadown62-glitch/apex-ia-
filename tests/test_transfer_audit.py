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

    def test_duplicate_expected_case(self):
        with self.assertRaises(ValueError):
            summarize_transfer([PairedScore("a", 0, 1)], expected_case_ids=["a", "a"])

    def test_invalid_expected_case(self):
        for value in ("", " ", None):
            with self.subTest(value=value), self.assertRaises(ValueError):
                summarize_transfer([PairedScore("a", 0, 1)], expected_case_ids=["a", value])

    def test_unexpected_case(self):
        with self.assertRaises(ValueError):
            summarize_transfer([PairedScore("a", 0, 1)], expected_case_ids=["b"])

    def test_input_types(self):
        for value in (True, False, None, "0.5"):
            with self.subTest(value=value), self.assertRaises(ValueError):
                summarize_transfer([PairedScore("a", value, 1)])

    def test_nonstring_case_id(self):
        with self.assertRaises(ValueError):
            summarize_transfer([PairedScore(None, 0, 1)])

    def test_order_invariant(self):
        rows = [PairedScore("a", .2, .5), PairedScore("b", .9, .8)]
        self.assertEqual(summarize_transfer(rows), summarize_transfer(reversed(rows)))
