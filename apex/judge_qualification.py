"""Conservative qualification of judge predictions on independently labelled cases.

No judge is executed or promoted here. A pass refers only to the frozen labels
and declared thresholds; it is not proof of correctness on other tasks.
"""
from __future__ import annotations

import hashlib
import json
from dataclasses import asdict, dataclass

from apex.judge_calibration import CalibrationCase, calibrate


@dataclass(frozen=True)
class JudgeLabel:
    case_id: str
    domain: str
    expected: bool

    def __post_init__(self):
        CalibrationCase(self.case_id, self.domain, self.expected, None)


@dataclass(frozen=True)
class JudgeRequirement:
    domain: str
    min_positive: int
    min_negative: int
    max_false_accept_bp: int
    min_recall_bp: int

    def __post_init__(self):
        if not isinstance(self.domain, str) or not self.domain.strip() or len(self.domain) > 160:
            raise ValueError("invalid domain")
        for value in (self.min_positive, self.min_negative):
            if type(value) is not int or not 1 <= value <= 10000:
                raise ValueError("invalid minimum sample")
        for value in (self.max_false_accept_bp, self.min_recall_bp):
            if type(value) is not int or not 0 <= value <= 10000:
                raise ValueError("invalid rate threshold")


def qualify_judge(labels: tuple[JudgeLabel, ...], requirements: tuple[JudgeRequirement, ...],
                  predictions: dict[str, bool | None]) -> dict:
    if not isinstance(labels, tuple) or not 1 <= len(labels) <= 10000 or any(not isinstance(x, JudgeLabel) for x in labels):
        raise ValueError("invalid fixed labels")
    ids = frozenset(x.case_id for x in labels)
    if len(ids) != len(labels):
        raise ValueError("duplicated label")
    if not isinstance(requirements, tuple) or not requirements or any(not isinstance(x, JudgeRequirement) for x in requirements):
        raise ValueError("invalid requirements")
    domains = {x.domain for x in labels}
    if {r.domain for r in requirements} != domains or len(requirements) != len(domains):
        raise ValueError("requirement domains differ from label set")
    if not isinstance(predictions, dict) or not predictions.keys() <= ids:
        raise ValueError("unexpected predictions")
    cases = tuple(CalibrationCase(x.case_id, x.domain, x.expected, predictions.get(x.case_id)) for x in labels)
    calibration = calibrate(cases, expected_ids=ids)
    results = {}
    for requirement in sorted(requirements, key=lambda x: x.domain):
        c = calibration["domains"][requirement.domain]
        positives = c["tp"] + c["fn"] + c["unknown_positive"]
        negatives = c["tn"] + c["fp"] + c["unknown_negative"]
        sufficient = positives >= requirement.min_positive and negatives >= requirement.min_negative
        unknown = c["unknown_positive"] + c["unknown_negative"]
        # Integer cross multiplication avoids floating-point threshold rounding.
        false_accept_exceeded = c["fp"] * 10000 > requirement.max_false_accept_bp * negatives
        recall_too_low = (c["tp"] + c["unknown_positive"]) * 10000 < requirement.min_recall_bp * positives
        fail = false_accept_exceeded or recall_too_low
        status = "FAIL" if fail else "INSUFFICIENT_EVIDENCE" if (unknown or not sufficient) else "PASS"
        results[requirement.domain] = {"status": status, "counts": c, "positive_cases": positives,
                                       "negative_cases": negatives, "requirements": asdict(requirement)}
    canonical = {"schema": "apex.judge-plan.v1",
                 "labels": [asdict(x) for x in sorted(labels, key=lambda x: x.case_id)],
                 "requirements": [asdict(x) for x in sorted(requirements, key=lambda x: x.domain)]}
    fingerprint = hashlib.sha256(json.dumps(canonical, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
    return {"schema": "apex.judge-qualification.v1", "plan_sha256": fingerprint, "domains": results,
            "all_declared_requirements_met": all(x["status"] == "PASS" for x in results.values()),
            "scope": "declared fixed label predictions only; no automatic promotion"}
