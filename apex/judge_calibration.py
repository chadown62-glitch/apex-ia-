"""Measure judge accuracy against a frozen labelled case set.

Pure reporting; does not execute a judge, alter permissions or promote it.
Unknown decisions are retained in the denominator of coverage and qualification.
"""
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class CalibrationCase:
    case_id: str
    domain: str
    expected: bool
    predicted: bool | None

    def __post_init__(self) -> None:
        for x in (self.case_id, self.domain):
            if not isinstance(x, str) or not x.strip() or len(x) > 160:
                raise ValueError("invalid case identity")
        if type(self.expected) is not bool or (self.predicted is not None and type(self.predicted) is not bool):
            raise ValueError("invalid verdict")


def _rate(n: int, d: int) -> float | None:
    return n / d if d else None


def calibrate(cases: tuple[CalibrationCase, ...], *, expected_ids: frozenset[str]) -> dict[str, object]:
    if not isinstance(cases, tuple) or not isinstance(expected_ids, frozenset) or not expected_ids:
        raise ValueError("fixed labelled set required")
    if any(not isinstance(c, CalibrationCase) for c in cases):
        raise ValueError("invalid case")
    if len(cases) != len(expected_ids) or {c.case_id for c in cases} != expected_ids:
        raise ValueError("missing, duplicated or unknown case")
    domains: dict[str, dict[str, int]] = {}
    for c in cases:
        counts = domains.setdefault(c.domain, dict(tp=0, tn=0, fp=0, fn=0, unknown_positive=0, unknown_negative=0))
        if c.predicted is None:
            counts["unknown_positive" if c.expected else "unknown_negative"] += 1
        elif c.expected:
            counts["tp" if c.predicted else "fn"] += 1
        else:
            counts["fp" if c.predicted else "tn"] += 1
    total = {k: sum(c[k] for c in domains.values()) for k in ("tp", "tn", "fp", "fn", "unknown_positive", "unknown_negative")}
    known = total["tp"] + total["tn"] + total["fp"] + total["fn"]
    negatives = total["tn"] + total["fp"] + total["unknown_negative"]
    positives = total["tp"] + total["fn"] + total["unknown_positive"]
    return {
        "schema": "apex.judge-calibration.v1",
        "cases": len(cases),
        "counts": total,
        "domains": dict(sorted(domains.items())),
        "coverage": _rate(known, len(cases)),
        "accuracy_all_cases": _rate(total["tp"] + total["tn"], len(cases)),
        "false_accept_rate_all_negative_cases": _rate(total["fp"], negatives),
        "positive_recall_all_positive_cases": _rate(total["tp"], positives),
        # A non-evaluable verdict cannot masquerade as zero false accepts.
        "all_cases_evaluated": known == len(cases),
    }
