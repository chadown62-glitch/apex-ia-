"""Model-neutral, paired comparison of pre-evaluated fixed cases.

No prompts are generated and no model, tool, or training action is executed.
An evaluator must provide independent, verified outcomes for the same cases.
"""
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class CaseOutcome:
    case_id: str
    domain: str
    score: int | None

    def __post_init__(self) -> None:
        for label in (self.case_id, self.domain):
            if not isinstance(label, str) or not label.strip() or len(label) > 160:
                raise ValueError("invalid case identifier")
        if self.score is not None and (type(self.score) is not int or not 0 <= self.score <= 100):
            raise ValueError("invalid score")


def _index(rows: tuple[CaseOutcome, ...]) -> dict[str, CaseOutcome]:
    if not isinstance(rows, tuple) or not rows:
        raise ValueError("non-empty immutable observations required")
    result: dict[str, CaseOutcome] = {}
    for row in rows:
        if not isinstance(row, CaseOutcome):
            raise ValueError("invalid observation")
        if row.case_id in result:
            raise ValueError("duplicate case")
        result[row.case_id] = row
    return result


def compare(
    reference: tuple[CaseOutcome, ...],
    candidate: tuple[CaseOutcome, ...],
    *, expected_ids: frozenset[str],
) -> dict[str, object]:
    """Strict per-case non-regression over the declared set.

    UNKNOWN stops qualification, rather than disappearing into an average.
    All results are paired; more than one case can belong to the same domain.
    """
    base = _index(reference)
    new = _index(candidate)
    if not isinstance(expected_ids, frozenset) or not expected_ids or base.keys() != expected_ids or new.keys() != expected_ids:
        raise ValueError("case set differs from frozen expectation")
    if any(base[k].domain != new[k].domain for k in expected_ids):
        raise ValueError("domain mismatch")
    outcomes = []
    domain_counts: dict[str, dict[str, int]] = {}
    for key in sorted(expected_ids):
        a, b = base[key], new[key]
        delta = None if a.score is None or b.score is None else b.score - a.score
        status = "unknown" if delta is None else "regressed" if delta < 0 else "improved" if delta > 0 else "equal"
        outcomes.append({"case": key, "domain": a.domain, "delta": delta, "status": status})
        counters = domain_counts.setdefault(a.domain, dict(unknown=0, regressed=0, improved=0, equal=0))
        counters[status] += 1
    total = {k: sum(c[k] for c in domain_counts.values())
             for k in ("unknown", "regressed", "improved", "equal")}
    deltas = [row["delta"] for row in outcomes if row["delta"] is not None]
    return {
        "schema": "apex.paired-quality.v1",
        "counts": total,
        "domains": domain_counts,
        "cases": outcomes,
        "mean_delta": sum(deltas) / len(deltas) if len(deltas) == len(outcomes) else None,
        "no_observed_regression": total["unknown"] == 0 and total["regressed"] == 0,
    }
