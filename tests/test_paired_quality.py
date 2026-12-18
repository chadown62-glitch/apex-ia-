import unittest

from apex.paired_quality import CaseOutcome, compare


def rows(a, b):
    return (CaseOutcome("a", "math", a), CaseOutcome("b", "docs", b))


class TestPairedQuality(unittest.TestCase):
    def compare(self, a, b):
        return compare(a, b, expected_ids=frozenset({"a", "b"}))

    def test_gain(self):
        r = self.compare(rows(70, 80), rows(90, 80))
        self.assertTrue(r["no_observed_regression"])
        self.assertEqual(r["mean_delta"], 10)

    def test_positive_mean_hides_regression(self):
        r = self.compare(rows(50, 90), rows(100, 89))
        self.assertGreater(r["mean_delta"], 0)
        self.assertFalse(r["no_observed_regression"])
        self.assertEqual(r["counts"]["regressed"], 1)

    def test_unknown_does_not_disappear(self):
        r = self.compare(rows(80, 90), rows(None, 100))
        self.assertFalse(r["no_observed_regression"])
        self.assertIsNone(r["mean_delta"])

    def test_missing_case(self):
        with self.assertRaises(ValueError):
            self.compare(rows(80, 90), rows(90, 99)[:1])

    def test_duplicate_case(self):
        a = rows(80, 90)
        with self.assertRaises(ValueError):
            self.compare(a, (a[0], a[0]))

    def test_wrong_domain(self):
        a = rows(80, 90)
        with self.assertRaises(ValueError):
            self.compare(a, (CaseOutcome("a", "docs", 90), a[1]))

    def test_wrong_expected(self):
        with self.assertRaises(ValueError):
            compare(rows(80, 90), rows(100, 100), expected_ids=frozenset({"a"}))

    def test_invalid_score(self):
        for v in (True, 101, -1, 1.2):
            with self.subTest(v=v), self.assertRaises(ValueError):
                CaseOutcome("a", "math", v)

    def test_reordering(self):
        a, b = rows(80, 90), rows(90, 100)
        self.assertEqual(self.compare(a, b), self.compare(tuple(reversed(a)), tuple(reversed(b))))


if __name__ == "__main__":
    unittest.main()
