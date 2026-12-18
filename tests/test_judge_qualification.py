import unittest
from dataclasses import replace

from apex.judge_qualification import JudgeLabel, JudgeRequirement, qualify_judge


LABELS = (JudgeLabel("a", "math", True), JudgeLabel("b", "math", True),
          JudgeLabel("c", "math", False), JudgeLabel("d", "math", False))
REQ = (JudgeRequirement("math", 2, 2, 0, 10000),)
PERFECT = {"a": True, "b": True, "c": False, "d": False}


class JudgeQualificationTests(unittest.TestCase):
    def test_perfect(self):
        value = qualify_judge(LABELS, REQ, PERFECT)
        self.assertTrue(value["all_declared_requirements_met"])

    def test_false_accept(self):
        value = qualify_judge(LABELS, REQ, dict(PERFECT, c=True))
        self.assertEqual(value["domains"]["math"]["status"], "FAIL")

    def test_false_reject(self):
        value = qualify_judge(LABELS, REQ, dict(PERFECT, a=False))
        self.assertEqual(value["domains"]["math"]["status"], "FAIL")

    def test_missing_negative(self):
        value = qualify_judge(LABELS, REQ, {k: v for k, v in PERFECT.items() if k != "c"})
        self.assertEqual(value["domains"]["math"]["status"], "INSUFFICIENT_EVIDENCE")

    def test_missing_positive(self):
        value = qualify_judge(LABELS, REQ, dict(PERFECT, a=None))
        self.assertEqual(value["domains"]["math"]["status"], "INSUFFICIENT_EVIDENCE")

    def test_undersampled(self):
        value = qualify_judge(LABELS, (replace(REQ[0], min_negative=3),), PERFECT)
        self.assertFalse(value["all_declared_requirements_met"])

    def test_fingerprint_order_and_thresholds(self):
        reference = qualify_judge(LABELS, REQ, PERFECT)["plan_sha256"]
        self.assertEqual(reference, qualify_judge(tuple(reversed(LABELS)), REQ, PERFECT)["plan_sha256"])
        self.assertNotEqual(reference, qualify_judge(LABELS, (replace(REQ[0], min_recall_bp=9000),), PERFECT)["plan_sha256"])

    def test_bad_input(self):
        with self.assertRaises(ValueError):
            qualify_judge(LABELS, REQ, dict(PERFECT, extra=False))
        with self.assertRaises(ValueError):
            qualify_judge(LABELS, REQ, dict(PERFECT, a=1))
        with self.assertRaises(ValueError):
            qualify_judge(LABELS + (LABELS[0],), REQ, PERFECT)
        with self.assertRaises(ValueError):
            qualify_judge(LABELS, (replace(REQ[0], domain="other"),), PERFECT)

    def test_boundary_rate(self):
        requirement = (replace(REQ[0], max_false_accept_bp=5000, min_recall_bp=5000),)
        self.assertTrue(qualify_judge(LABELS, requirement, dict(PERFECT, a=False, c=True))["all_declared_requirements_met"])
