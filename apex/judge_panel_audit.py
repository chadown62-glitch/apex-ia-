"""Descriptive audit of manually supplied judge observations on frozen labels.

No judge is called, routed, ranked, promoted or authorized to act.
"""
from __future__ import annotations

from itertools import combinations

from apex.judge_qualification import JudgeLabel, JudgeRequirement, qualify_judge

_STATUSES = ("agree_correct", "agree_incorrect", "disagree", "unknown")


def audit_panel(labels: tuple[JudgeLabel, ...], requirements: tuple[JudgeRequirement, ...],
                predictions: dict[str, dict[str, bool | None]]) -> dict:
    if not isinstance(predictions, dict) or not 2 <= len(predictions) <= 8:
        raise ValueError("two to eight named judge reports required")
    if any(not isinstance(name, str) or not name.strip() or len(name) > 160
           for name in predictions):
        raise ValueError("invalid judge label")
    names = sorted(predictions)
    individual = {
        name: qualify_judge(labels, requirements, predictions[name])
        for name in names
    }
    fingerprints = {value["plan_sha256"] for value in individual.values()}
    if len(fingerprints) != 1:
        raise ValueError("qualification plan differs")
    domains = sorted({label.domain for label in labels})
    pairs = []
    for first, second in combinations(names, 2):
        per_domain = {domain: dict.fromkeys(_STATUSES, 0) for domain in domains}
        for label in labels:
            a = predictions[first].get(label.case_id)
            b = predictions[second].get(label.case_id)
            status = ("unknown" if a is None or b is None else
                      "disagree" if a != b else
                      "agree_correct" if a == label.expected else "agree_incorrect")
            per_domain[label.domain][status] += 1
        counts = {key: sum(row[key] for row in per_domain.values()) for key in _STATUSES}
        pairs.append({"first": first, "second": second, "counts": counts,
                      "domains": per_domain})
    return {
        "schema": "apex.judge-panel-audit.v1",
        "plan_sha256": next(iter(fingerprints)),
        "case_count": len(labels),
        "judge_count": len(names),
        "individual": individual,
        "pairwise": pairs,
        "all_declared_requirements_met": all(
            item["all_declared_requirements_met"] for item in individual.values()),
        "independence_verified": False,
        "production_qualified": False,
        "action_authorized": False,
    }
