import unittest

from apex.qualification_register import Evidence, FIRST_BATCH, PROPOSALS, Result, Scope, summarize


class TestRegister(unittest.TestCase):
    def setUp(self):
        self.scope = Scope("build-1", "fixture-pc", "fixture-model")

    def evidence(self, proposal="APEX-RD-008", result=Result.REAL_PASS, reviewed=True):
        return Evidence(proposal, self.scope, result, "fixture", reviewed)

    def test_exact_counts(self):
        self.assertEqual(len(PROPOSALS), 50)
        self.assertEqual(len(FIRST_BATCH), 25)

    def test_empty_never_pass(self):
        r = summarize(self.scope, ())
        self.assertEqual(r["declared_reviewed_real_pass_total"], 0)

    def test_simulation_never_counts(self):
        r = summarize(self.scope, (self.evidence(result=Result.SIMULATED, reviewed=False),))
        self.assertEqual(r["declared_reviewed_real_pass_first_batch"], 0)

    def test_unreviewed_real_pass_never_counts(self):
        r = summarize(self.scope, (self.evidence(reviewed=False),))
        self.assertEqual(r["declared_reviewed_real_pass_total"], 0)

    def test_scoped_reviewed_pass(self):
        r = summarize(self.scope, (self.evidence(), self.evidence("APEX-RD-001")))
        self.assertEqual(r["declared_reviewed_real_pass_total"], 2)
        self.assertEqual(r["declared_reviewed_real_pass_first_batch"], 1)

    def test_foreign_model_rejected(self):
        with self.assertRaises(ValueError):
            summarize(Scope("build-1", "fixture-pc", "other"), (self.evidence(),))

    def test_duplicates_rejected(self):
        with self.assertRaises(ValueError):
            summarize(self.scope, (self.evidence(), self.evidence()))

    def test_failed_review_rejected(self):
        with self.assertRaises(ValueError):
            self.evidence(result=Result.REAL_FAIL)

    def test_unknown_proposal(self):
        with self.assertRaises(ValueError):
            self.evidence("APEX-RD-051")


if __name__ == "__main__":
    unittest.main()
