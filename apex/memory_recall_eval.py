"""Evaluate read-only context selections against independently labelled IDs.

This measures selection, not truth of generated answers or user/project ACLs.
No memory content is returned in the report, and nothing is persisted.
"""
from __future__ import annotations

from dataclasses import dataclass

from apex.memory_context import ContextSelection


def _ids(values):
    return isinstance(values, frozenset) and all(isinstance(v, str) and v.strip() for v in values)


@dataclass(frozen=True)
class RecallExpectation:
    case_id: str
    relevant: frozenset[str]
    forbidden: frozenset[str]

    def __post_init__(self):
        if not isinstance(self.case_id, str) or not self.case_id.strip():
            raise ValueError("invalid case identity")
        if not _ids(self.relevant) or not _ids(self.forbidden) or self.relevant & self.forbidden:
            raise ValueError("invalid labels")


def evaluate_recall(expectations: tuple[RecallExpectation, ...], selections: dict[str, ContextSelection]) -> dict:
    if not isinstance(expectations, tuple) or not 1 <= len(expectations) <= 10000:
        raise ValueError("fixed nonempty case set required")
    if any(not isinstance(case, RecallExpectation) for case in expectations):
        raise ValueError("invalid case")
    ids = {case.case_id for case in expectations}
    if len(ids) != len(expectations) or not isinstance(selections, dict) or not selections.keys() <= ids:
        raise ValueError("duplicate or unknown case")
    counts = dict(retrieved=0, relevant=0, true_positive=0, forbidden_retrieved=0,
                  correct_abstention=0, expected_abstentions=0, unknown_cases=0, exact_cases=0)
    rows = []
    for case in sorted(expectations, key=lambda case: case.case_id):
        counts["relevant"] += len(case.relevant)
        counts["expected_abstentions"] += not case.relevant
        result = selections.get(case.case_id)
        if result is None or (isinstance(result, ContextSelection) and result.status == "AMBIGUOUS_SNAPSHOT"):
            counts["unknown_cases"] += 1
            rows.append({"case": case.case_id, "status": "UNKNOWN"})
            continue
        if not isinstance(result, ContextSelection) or result.status not in ("CANDIDATES", "ABSTAIN"):
            raise ValueError("invalid selection")
        returned = {item.record_id for item in result.items}
        if len(returned) != len(result.items) or bool(returned) != (result.status == "CANDIDATES"):
            raise ValueError("inconsistent selection")
        tp = len(returned & case.relevant)
        forbidden = len(returned & case.forbidden)
        exact = returned == case.relevant
        counts["retrieved"] += len(returned)
        counts["true_positive"] += tp
        counts["forbidden_retrieved"] += forbidden
        counts["correct_abstention"] += not case.relevant and not returned
        counts["exact_cases"] += exact
        rows.append({"case": case.case_id, "status": "PASS" if exact else "FAIL",
                     "retrieved": len(returned), "relevant_retrieved": tp, "forbidden_retrieved": forbidden})
    def ratio(a, b):
        return a / b if b else None
    return {"schema": "apex.memory-recall-eval.v1", "cases": rows, "counts": counts,
            "precision_observed": ratio(counts["true_positive"], counts["retrieved"]),
            "recall_all_expected": ratio(counts["true_positive"], counts["relevant"]),
            "abstention_accuracy": ratio(counts["correct_abstention"], counts["expected_abstentions"]),
            "all_cases_exact": counts["exact_cases"] == len(expectations),
            "scope": "caller-labelled selection fixtures only; not answer accuracy or access control"}
