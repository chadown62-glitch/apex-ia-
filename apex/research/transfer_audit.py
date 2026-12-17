"""Offline evaluation of paired transfer benchmark scores (no model updates)."""
from __future__ import annotations

import math
from collections.abc import Iterable
from dataclasses import dataclass


@dataclass(frozen=True)
class PairedScore:
    case_id: str
    baseline: float
    candidate: float


@dataclass(frozen=True)
class TransferReport:
    cases: int
    improved: int
    regressed: int
    unchanged: int
    mean_delta: float
    worst_delta: float


def summarize_transfer(
    scores: Iterable[PairedScore], *, expected_case_ids: Iterable[str] | None = None
) -> TransferReport:
    """Summarize paired scores; provide expected IDs to detect omitted cases."""
    expected: set[str] | None = None
    if expected_case_ids is not None:
        expected = set()
        for case_id in expected_case_ids:
            if not isinstance(case_id, str) or not case_id.strip() or case_id in expected:
                raise ValueError("invalid or duplicate expected case ID")
            expected.add(case_id)
    seen: set[str] = set()
    deltas: list[float] = []
    for score in scores:
        if not isinstance(score.case_id, str) or not score.case_id.strip() or score.case_id in seen:
            raise ValueError("blank or duplicate case ID")
        if not all(
            isinstance(x, (int, float)) and not isinstance(x, bool) and 0 <= x <= 1
            for x in (score.baseline, score.candidate)
        ):
            raise ValueError("scores must be finite probabilities")
        seen.add(score.case_id)
        deltas.append(score.candidate - score.baseline)
    if expected is not None and seen != expected:
        raise ValueError("case coverage mismatch")
    if not deltas:
        raise ValueError("at least one paired case required")
    return TransferReport(
        cases=len(deltas),
        improved=sum(d > 0 for d in deltas),
        regressed=sum(d < 0 for d in deltas),
        unchanged=sum(d == 0 for d in deltas),
        mean_delta=math.fsum(deltas) / len(deltas),
        worst_delta=min(deltas),
    )
