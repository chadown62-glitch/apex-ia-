"""Descriptive competency profiles over a frozen, externally evaluated case set.

No evaluation is delegated to a model; this does not authenticate scores or
establish specialist competence beyond the supplied cases.
"""
from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass, asdict

from apex.paired_quality import CaseOutcome


def _label(value):
    if not isinstance(value, str) or not value.strip() or len(value) > 160:
        raise ValueError("invalid identity")


@dataclass(frozen=True)
class CaseSpec:
    case_id: str
    domain: str

    def __post_init__(self):
        _label(self.case_id)
        _label(self.domain)


@dataclass(frozen=True)
class DomainRequirement:
    domain: str
    minimum_cases: int
    minimum_score: int

    def __post_init__(self):
        _label(self.domain)
        if type(self.minimum_cases) is not int or not 1 <= self.minimum_cases <= 10000:
            raise ValueError("invalid coverage requirement")
        if type(self.minimum_score) is not int or not 0 <= self.minimum_score <= 100:
            raise ValueError("invalid threshold")


@dataclass(frozen=True)
class ProfilePlan:
    suite_id: str
    cases: tuple[CaseSpec, ...]
    requirements: tuple[DomainRequirement, ...]

    def __post_init__(self):
        _label(self.suite_id)
        if not isinstance(self.cases, tuple) or not 1 <= len(self.cases) <= 10000 or any(not isinstance(c, CaseSpec) for c in self.cases):
            raise ValueError("invalid fixed cases")
        if not isinstance(self.requirements, tuple) or not self.requirements or any(not isinstance(r, DomainRequirement) for r in self.requirements):
            raise ValueError("invalid requirements")
        if len({c.case_id for c in self.cases}) != len(self.cases):
            raise ValueError("duplicate case")
        domains = {r.domain for r in self.requirements}
        if len(domains) != len(self.requirements) or domains != {c.domain for c in self.cases}:
            raise ValueError("case domains and requirements differ")

    @property
    def fingerprint(self):
        canonical = {"schema": "apex.competency-plan.v1", "suite_id": self.suite_id,
                     "cases": [asdict(c) for c in sorted(self.cases, key=lambda c: c.case_id)],
                     "requirements": [asdict(r) for r in sorted(self.requirements, key=lambda r: r.domain)]}
        return hashlib.sha256(json.dumps(canonical, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def profile(plan: ProfilePlan, outcomes: tuple[CaseOutcome, ...]) -> dict:
    if not isinstance(plan, ProfilePlan) or not isinstance(outcomes, tuple):
        raise ValueError("fixed plan and observations required")
    specs = {c.case_id: c.domain for c in plan.cases}
    observed = {}
    for item in outcomes:
        if not isinstance(item, CaseOutcome) or item.case_id in observed or specs.get(item.case_id) != item.domain:
            raise ValueError("unexpected, duplicated or mismatched case")
        observed[item.case_id] = item.score
    grouped = {r.domain: [] for r in plan.requirements}
    for case in plan.cases:
        grouped[case.domain].append(observed.get(case.case_id))
    results = {}
    for requirement in sorted(plan.requirements, key=lambda r: r.domain):
        scores = grouped[requirement.domain]
        known = [score for score in scores if score is not None]
        below = sum(score < requirement.minimum_score for score in known)
        complete = len(known) == len(scores)
        enough = len(scores) >= requirement.minimum_cases
        state = "FAIL" if below else "INSUFFICIENT_EVIDENCE" if not (complete and enough) else "PASS"
        results[requirement.domain] = {
            "expected_cases": len(scores), "evaluated_cases": len(known), "unknown_cases": len(scores) - len(known),
            "coverage": len(known) / len(scores), "minimum_cases": requirement.minimum_cases,
            "minimum_score_per_case": requirement.minimum_score, "below_threshold": below,
            "observed_mean": sum(known) / len(known) if known else None,
            "status": state,
        }
    return {"schema": "apex.competency-profile.v1", "suite_id": plan.suite_id,
            "plan_sha256": plan.fingerprint, "domains": results,
            "all_declared_requirements_met": all(v["status"] == "PASS" for v in results.values()),
            "scope": "declared fixed case outcomes only; not authenticated or general competence"}
