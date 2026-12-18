import unittest
from dataclasses import replace

from apex.competency_profile import CaseSpec, DomainRequirement, ProfilePlan, profile
from apex.paired_quality import CaseOutcome


def plan():
    return ProfilePlan("suite-1", (CaseSpec("a", "math"), CaseSpec("b", "math"), CaseSpec("c", "extraction")),
                       (DomainRequirement("math", 2, 80), DomainRequirement("extraction", 1, 100)))


def outcomes():
    return (CaseOutcome("a", "math", 80), CaseOutcome("b", "math", 90), CaseOutcome("c", "extraction", 100))


class CompetencyTests(unittest.TestCase):
    def test_pass(self):
        result = profile(plan(), outcomes())
        self.assertTrue(result["all_declared_requirements_met"])
        self.assertEqual(result["domains"]["math"]["observed_mean"], 85)

    def test_low_case_not_hidden_by_average(self):
        rows = (CaseOutcome("a", "math", 60), CaseOutcome("b", "math", 100), outcomes()[2])
        result = profile(plan(), rows)
        self.assertEqual(result["domains"]["math"]["status"], "FAIL")

    def test_missing_and_unknown(self):
        result = profile(plan(), (CaseOutcome("a", "math", None), outcomes()[2]))
        math = result["domains"]["math"]
        self.assertEqual(math["unknown_cases"], 2)
        self.assertIsNone(math["observed_mean"])
        self.assertFalse(result["all_declared_requirements_met"])

    def test_minimum_sample_size(self):
        p = replace(plan(), requirements=(DomainRequirement("math", 3, 80), plan().requirements[1]))
        self.assertEqual(profile(p, outcomes())["domains"]["math"]["status"], "INSUFFICIENT_EVIDENCE")

    def test_bad_case_data(self):
        rows = outcomes()
        for bad in (rows + (rows[0],), rows + (CaseOutcome("unknown", "math", 100),),
                    (CaseOutcome("a", "extraction", 100),)):
            with self.assertRaises(ValueError):
                profile(plan(), bad)

    def test_plan_order_independent(self):
        p = plan()
        self.assertEqual(p.fingerprint, replace(p, cases=tuple(reversed(p.cases)),
                         requirements=tuple(reversed(p.requirements))).fingerprint)

    def test_threshold_change_has_new_fingerprint(self):
        p = plan()
        self.assertNotEqual(p.fingerprint, replace(p, requirements=(DomainRequirement("math", 2, 81),
                                                                    p.requirements[1])).fingerprint)

    def test_plan_validation(self):
        p = plan()
        with self.assertRaises(ValueError):
            replace(p, cases=p.cases + (p.cases[0],))
        with self.assertRaises(ValueError):
            replace(p, requirements=p.requirements[:-1])
        with self.assertRaises(ValueError):
            DomainRequirement("math", True, 80)
