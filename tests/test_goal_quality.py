import random
import unittest

from apex.goal_quality import Contract, Criterion, Decision, GoalGate, Level, Report, artefact_digest


def contract(level=Level.ADVANCED, rounds=5, stagnation=2):
    return Contract("mission locale : note technique", level, (
        Criterion("exactitude", 95, ("tests", "verification")),
        Criterion("couverture", 95, ("verification", "relecture")),
    ), rounds, stagnation)


def reports(candidate, a, b):
    return tuple(Report(candidate, criterion, judge, score, "fixture: independent observation")
                 for criterion, judge, score in (
                     ("exactitude", "tests", a), ("exactitude", "verification", a),
                     ("couverture", "verification", b), ("couverture", "relecture", b)))


def digest(n):
    return artefact_digest(str(n).encode())


class TestGoalQuality(unittest.TestCase):
    def test_progress(self):
        gate = GoalGate(contract())
        self.assertEqual(gate.submit(digest(1), reports(digest(1), 75, 80)).decision, Decision.IMPROVE)
        self.assertEqual(gate.submit(digest(2), reports(digest(2), 90, 92)).decision, Decision.IMPROVE)
        self.assertEqual(gate.submit(digest(3), reports(digest(3), 95, 96)).decision, Decision.REVIEW)
        self.assertEqual(gate.best.candidate, digest(3))

    def test_regression_rejected_even_with_other_gain(self):
        gate = GoalGate(contract())
        gate.submit(digest(1), reports(digest(1), 94, 80))
        result = gate.submit(digest(2), reports(digest(2), 93, 100))
        self.assertFalse(result.retained)
        self.assertEqual(gate.best.candidate, digest(1))

    def test_judge_regression_hidden_by_minimum(self):
        gate = GoalGate(contract())
        data = reports(digest(1), 80, 90)
        first = (Report(digest(1), "exactitude", "tests", 99, "fixture"), *data[1:])
        gate.submit(digest(1), first)
        result = gate.submit(digest(2), reports(digest(2), 95, 95))
        self.assertFalse(result.retained)
        self.assertEqual(gate.best.candidate, digest(1))

    def test_single_low_judge_is_not_averaged(self):
        gate = GoalGate(contract())
        data = reports(digest(1), 100, 100)
        changed = (Report(digest(1), "exactitude", "tests", 30, "fixture"), *data[1:])
        self.assertEqual(dict(gate.submit(digest(1), changed).scores)["exactitude"], 30)
        self.assertIsNone(gate.terminal)

    def test_missing_blocked(self):
        gate = GoalGate(contract())
        self.assertEqual(gate.submit(digest(1), reports(digest(1), 99, 99)[:-1]).decision, Decision.BLOCKED)

    def test_unknown_blocked(self):
        gate = GoalGate(contract())
        self.assertEqual(gate.submit(digest(1), reports(digest(1), None, 100)).decision, Decision.BLOCKED)

    def test_wrong_digest_blocked(self):
        gate = GoalGate(contract())
        self.assertEqual(gate.submit(digest(2), reports(digest(1), 100, 100)).decision, Decision.BLOCKED)

    def test_duplicate_judge_blocked(self):
        gate = GoalGate(contract())
        data = reports(digest(1), 100, 100)
        self.assertEqual(gate.submit(digest(1), (*data, data[0])).decision, Decision.BLOCKED)

    def test_unregistered_judge_blocked(self):
        gate = GoalGate(contract())
        data = reports(digest(1), 100, 100)
        extra = Report(digest(1), "exactitude", "unknown", 100, "fixture")
        self.assertEqual(gate.submit(digest(1), (*data, extra)).decision, Decision.BLOCKED)

    def test_budget(self):
        gate = GoalGate(contract(rounds=2))
        gate.submit(digest(1), reports(digest(1), 75, 80))
        self.assertEqual(gate.submit(digest(2), reports(digest(2), 80, 85)).decision, Decision.BUDGET)

    def test_stagnation(self):
        gate = GoalGate(contract())
        for n in (1, 2):
            gate.submit(digest(n), reports(digest(n), 90, 90))
        self.assertEqual(gate.submit(digest(3), reports(digest(3), 90, 90)).decision, Decision.STAGNATED)

    def test_duplicate_candidate(self):
        gate = GoalGate(contract())
        gate.submit(digest(1), reports(digest(1), 90, 90))
        self.assertFalse(gate.submit(digest(1), reports(digest(1), 100, 100)).retained)
        self.assertEqual(gate.best.candidate, digest(1))

    def test_cancel(self):
        gate = GoalGate(contract())
        gate.cancel()
        self.assertEqual(gate.terminal, Decision.CANCELLED)
        with self.assertRaises(RuntimeError):
            gate.submit(digest(1), reports(digest(1), 100, 100))

    def test_terminal_review(self):
        gate = GoalGate(contract())
        gate.submit(digest(1), reports(digest(1), 100, 100))
        with self.assertRaises(RuntimeError):
            gate.submit(digest(2), reports(digest(2), 100, 100))
        gate.cancel()
        self.assertEqual(gate.terminal, Decision.REVIEW)

    def test_invalid_scores(self):
        for value in (True, -1, 101, 80.0, float("nan")):
            with self.subTest(value=value), self.assertRaises(ValueError):
                Report(digest(1), "a", "j", value, "fixture")

    def test_bad_digest(self):
        with self.assertRaises(ValueError):
            Report("fake", "a", "j", 90, "fixture")

    def test_weak_contract(self):
        with self.assertRaises(ValueError):
            Contract("goal", Level.EXPERT, (Criterion("a", 94, ("j", "j2")),), 4, 2)
        with self.assertRaises(ValueError):
            Contract("goal", Level.ADVANCED, (Criterion("a", 90, ("j",)),), 4, 2)

    def test_duplicate_criteria(self):
        c = Criterion("a", 100, ("j", "j2"))
        with self.assertRaises(ValueError):
            Contract("goal", Level.EXPERT, (c, c), 4, 2)

    def test_duplicate_judge_config(self):
        with self.assertRaises(ValueError):
            Criterion("a", 100, ("j", "j"))

    def test_invalid_budget(self):
        for n in (0, 51, True, 2.5):
            with self.subTest(n=n), self.assertRaises(ValueError):
                contract(rounds=n)

    def test_last_round_success_precedes_budget(self):
        gate = GoalGate(contract(rounds=1, stagnation=1))
        self.assertEqual(gate.submit(digest(1), reports(digest(1), 95, 95)).decision, Decision.REVIEW)

    def test_seeded_monotonicity_campaign(self):
        for seed in range(100):
            rng = random.Random(seed)
            gate = GoalGate(contract(rounds=10, stagnation=10))
            for n in range(10):
                if gate.terminal is not None:
                    break
                before = gate.best
                sha = artefact_digest(f"{seed}/{n}".encode())
                data = reports(sha, rng.randrange(70, 101), rng.randrange(70, 101))
                outcome = gate.submit(sha, data)
                if outcome.retained and before is not None:
                    old = {(r.criterion, r.judge): r.score for r in before.reports}
                    new = {(r.criterion, r.judge): r.score for r in outcome.reports}
                    self.assertTrue(all(new[key] >= value for key, value in old.items()))
                if outcome.decision == Decision.REVIEW:
                    self.assertTrue(all(score >= 95 for _, score in outcome.scores))
            self.assertIsNotNone(gate.terminal)
            self.assertLessEqual(len(gate.history), 10)

    def test_history_contains_failure(self):
        gate = GoalGate(contract())
        gate.submit(digest(1), reports(digest(1), 95, 70))
        gate.submit(digest(2), reports(digest(2), 94, 100))
        self.assertEqual(len(gate.history), 2)
        self.assertIn("regression: exactitude/tests", gate.history[-1].reasons)


if __name__ == "__main__":
    unittest.main()
