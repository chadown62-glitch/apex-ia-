import unittest

from apex.text_review import TextReviewPlan, compare_documents


def plan():
    return TextReviewPlan(("Overview", "Evidence"), 1, 200)


class TextReviewTests(unittest.TestCase):
    def test_candidate_pass(self):
        result = compare_documents(plan(), "Overview\ntext", "Overview\nEvidence\ntext")
        self.assertEqual(result["decision"], "review")
        self.assertEqual(result["retained_sha256"], result["candidate_sha256"])
        self.assertTrue(result["candidate_evaluated"])

    def test_regression_not_retained(self):
        result = compare_documents(plan(), "Overview", "Evidence")
        self.assertEqual(result["retained_sha256"], result["reference_sha256"])
        self.assertEqual(result["decision"], "budget")
        self.assertIn("regression: line-01/structural-check", result["rounds"][1]["reasons"])

    def test_reference_already_passes(self):
        result = compare_documents(plan(), "Overview\nEvidence", "invalid")
        self.assertEqual(result["decision"], "review")
        self.assertFalse(result["candidate_evaluated"])
        self.assertEqual(result["retained_sha256"], result["reference_sha256"])

    def test_same_document_no_fake_improvement(self):
        result = compare_documents(plan(), "Overview", "Overview")
        self.assertFalse(result["rounds"][1]["retained"])

    def test_length(self):
        p = TextReviewPlan(("Overview",), 20, 100)
        result = compare_documents(p, "Overview", "Overview\n" + "x"*30)
        self.assertEqual(result["rounds"][0]["scores"]["length"], 0)
        self.assertEqual(result["decision"], "review")

    def test_exact_lines_not_substrings(self):
        result = compare_documents(plan(), "Overview", "Overview\nEvidence extra")
        self.assertNotEqual(result["decision"], "review")

    def test_privacy(self):
        result = compare_documents(plan(), "private-reference", "private-candidate")
        self.assertNotIn("private-reference", str(result))
        self.assertNotIn("private-candidate", str(result))

    def test_invalid_plan(self):
        for req in (("x", "x"), ("x\ny",), (), ("",)):
            with self.assertRaises(ValueError):
                TextReviewPlan(req, 1, 100)

    def test_plan_digest_binds_requirements(self):
        self.assertNotEqual(plan().fingerprint, TextReviewPlan(("Overview", "Evidence"), 1, 201).fingerprint)

    def test_bound(self):
        with self.assertRaises(ValueError):
            compare_documents(plan(), "Overview", "x"*100001)
