import unittest

from apex.judge_calibration import CalibrationCase, calibrate


def case(i, expected, predicted, domain="fixture"):
    return CalibrationCase(str(i), domain, expected, predicted)


def run(*cases):
    return calibrate(cases, expected_ids=frozenset(c.case_id for c in cases))


class TestJudgeCalibration(unittest.TestCase):
    def test_counts(self):
        r = run(case(1, True, True), case(2, False, False),
                case(3, False, True), case(4, True, False))
        self.assertEqual(r["counts"]["fp"], 1)
        self.assertEqual(r["coverage"], 1.0)
        self.assertEqual(r["accuracy_all_cases"], .5)

    def test_unknown_counted(self):
        r = run(case(1, False, None), case(2, True, True))
        self.assertEqual(r["coverage"], .5)
        self.assertFalse(r["all_cases_evaluated"])
        self.assertEqual(r["counts"]["unknown_negative"], 1)

    def test_no_negative_cases(self):
        self.assertIsNone(run(case(1, True, True))["false_accept_rate_all_negative_cases"])

    def test_domain_separation(self):
        r = run(case(1, False, True, "math"), case(2, False, False, "docs"))
        self.assertEqual(r["domains"]["math"]["fp"], 1)
        self.assertEqual(r["domains"]["docs"]["tn"], 1)

    def test_missing_case(self):
        with self.assertRaises(ValueError):
            calibrate((case(1, True, True),), expected_ids=frozenset({"1", "2"}))

    def test_duplicate_case(self):
        with self.assertRaises(ValueError):
            run(case(1, True, True), case(1, True, False))

    def test_invalid_integer_verdict(self):
        with self.assertRaises(ValueError):
            case(1, True, 1)


if __name__ == "__main__":
    unittest.main()
