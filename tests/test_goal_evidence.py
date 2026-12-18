import unittest
from dataclasses import replace

from apex.goal_evidence import JudgeBinding, Observation, ScopedQualityReview, contract_digest
from apex.goal_quality import Contract, Criterion, Decision, Level, Report, artefact_digest


def sha(value):
    return artefact_digest(value.encode())


def contract():
    return Contract("note technique", Level.EXPERT, (Criterion("accuracy", 95, ("test", "review")),), 4, 2)


def panel():
    return (JudgeBinding("test", "fixture-tests", "v1"), JudgeBinding("review", "fixture-review", "v2"))


def observations(c, candidate, score, run="run-1"):
    return tuple(
        Observation(run, contract_digest(c), p.source, p.protocol, sha(p.judge + candidate),
                    Report(candidate, "accuracy", p.judge, score, "fixture"))
        for p in panel()
    )


class TestEvidence(unittest.TestCase):
    def make_review(self):
        return ScopedQualityReview(contract(), "run-1", panel(), reference_sha=sha("base"))

    def test_digest_changes_for_threshold(self):
        c = contract()
        self.assertNotEqual(contract_digest(c), contract_digest(replace(
            c, criteria=(Criterion("accuracy", 96, ("test", "review")),))))

    def test_digest_changes_for_objective_and_budget(self):
        c = contract()
        self.assertNotEqual(contract_digest(c), contract_digest(replace(c, objective="other")))
        self.assertNotEqual(contract_digest(c), contract_digest(replace(c, max_rounds=5)))

    def test_canonical_panel_order(self):
        c = contract()
        self.assertEqual(contract_digest(c), contract_digest(replace(
            c, criteria=(Criterion("accuracy", 95, ("review", "test")),))))

    def test_reference_required(self):
        r = self.make_review()
        self.assertEqual(r.submit(sha("new"), observations(contract(), sha("new"), 100)).decision,
                         Decision.BLOCKED)

    def test_reference_then_improvement(self):
        r = self.make_review()
        self.assertEqual(r.submit(sha("base"), observations(contract(), sha("base"), 85)).decision,
                         Decision.IMPROVE)
        self.assertEqual(r.submit(sha("new"), observations(contract(), sha("new"), 95)).decision,
                         Decision.REVIEW)
        self.assertEqual(r.best.candidate, sha("new"))
        self.assertEqual(len(r.observations), 2)

    def test_reference_regression(self):
        r = self.make_review()
        r.submit(sha("base"), observations(contract(), sha("base"), 90))
        self.assertFalse(r.submit(sha("new"), observations(contract(), sha("new"), 89)).retained)
        self.assertEqual(r.best.candidate, sha("base"))

    def test_wrong_run(self):
        r = self.make_review()
        self.assertEqual(r.submit(sha("base"), observations(contract(), sha("base"), 100, "other")).decision,
                         Decision.BLOCKED)

    def test_wrong_contract(self):
        r = self.make_review()
        c = replace(contract(), objective="other")
        self.assertEqual(r.submit(sha("base"), observations(c, sha("base"), 100)).decision, Decision.BLOCKED)

    def test_wrong_source(self):
        r = self.make_review()
        data = observations(contract(), sha("base"), 100)
        self.assertEqual(r.submit(sha("base"), (replace(data[0], source="unregistered"), data[1])).decision,
                         Decision.BLOCKED)

    def test_wrong_protocol(self):
        r = self.make_review()
        data = observations(contract(), sha("base"), 100)
        self.assertEqual(r.submit(sha("base"), (replace(data[0], protocol="v9"), data[1])).decision,
                         Decision.BLOCKED)

    def test_duplicate_evidence(self):
        r = self.make_review()
        data = observations(contract(), sha("base"), 100)
        self.assertEqual(r.submit(sha("base"), (data[0], replace(data[1], evidence_sha=data[0].evidence_sha))).decision,
                         Decision.BLOCKED)

    def test_duplicate_source_declared(self):
        bindings = panel()
        with self.assertRaises(ValueError):
            ScopedQualityReview(contract(), "run-1", (bindings[0], replace(bindings[1], source=bindings[0].source)),
                                reference_sha=sha("base"))

    def test_unknown_stays_unknown(self):
        r = self.make_review()
        data = observations(contract(), sha("base"), None)
        self.assertEqual(r.submit(sha("base"), data).decision, Decision.BLOCKED)

    def test_cancel_stops_submission(self):
        r = self.make_review()
        r.cancel()
        self.assertEqual(r.terminal, Decision.CANCELLED)
        with self.assertRaises(RuntimeError):
            r.submit(sha("base"), observations(contract(), sha("base"), 100))


if __name__ == "__main__":
    unittest.main()
