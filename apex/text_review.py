"""Offline mechanical review of two user-supplied text documents.

Checks exact required lines and length only. No model calls, tool execution,
file writes, factual assessment or independent model judge is provided.
"""
from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass

from apex.goal_evidence import JudgeBinding, Observation, ScopedQualityReview, contract_digest
from apex.goal_quality import Contract, Criterion, Decision, Level, Report, artefact_digest


@dataclass(frozen=True)
class TextReviewPlan:
    required_lines: tuple[str, ...]
    min_chars: int
    max_chars: int

    def __post_init__(self):
        if not isinstance(self.required_lines, tuple) or not 1 <= len(self.required_lines) <= 32:
            raise ValueError("one to 32 exact required lines")
        for line in self.required_lines:
            if not isinstance(line, str) or not line.strip() or len(line) > 160 or line.splitlines() != [line]:
                raise ValueError("invalid single-line requirement")
        if len(set(self.required_lines)) != len(self.required_lines):
            raise ValueError("duplicate line")
        if (type(self.min_chars) is not int or type(self.max_chars) is not int
                or not 1 <= self.min_chars <= self.max_chars <= 100000):
            raise ValueError("invalid character limits")

    @property
    def fingerprint(self):
        payload = {"schema": "apex.text-review-plan.v1", "lines": self.required_lines,
                   "min_chars": self.min_chars, "max_chars": self.max_chars}
        return hashlib.sha256(json.dumps(payload, sort_keys=True, ensure_ascii=True,
                                         separators=(",", ":")).encode("ascii")).hexdigest()

    def contract(self):
        names = [f"line-{i+1:02d}" for i in range(len(self.required_lines))] + ["length"]
        return Contract(f"Mechanical document review {self.fingerprint}", Level.STANDARD,
                        tuple(Criterion(name, 100, ("structural-check",)) for name in names), 2, 2)


def _digest_text(text: str):
    if not isinstance(text, str) or len(text) > 100000:
        raise ValueError("invalid text or exceeds input bound")
    return artefact_digest(text.encode("utf-8"))


def _observations(plan, contract, text, run_id):
    candidate = _digest_text(text)
    lines = set(text.splitlines())
    scores = [100 if line in lines else 0 for line in plan.required_lines]
    scores.append(100 if plan.min_chars <= len(text) <= plan.max_chars else 0)
    result = []
    for criterion, score in zip(contract.criteria, scores):
        evidence = json.dumps([plan.fingerprint, candidate, criterion.name, score], separators=(",", ":"))
        result.append(Observation(run_id, contract_digest(contract), "deterministic-text-checker",
                                  "exact-lines-v1", artefact_digest(evidence.encode("ascii")),
                                  Report(candidate, criterion.name, "structural-check", score, "local-structural-check")))
    return tuple(result)


def compare_documents(plan: TextReviewPlan, reference: str, candidate: str) -> dict:
    if not isinstance(plan, TextReviewPlan):
        raise ValueError("fixed document plan required")
    base_sha, new_sha = _digest_text(reference), _digest_text(candidate)
    contract = plan.contract()
    run_id = artefact_digest((plan.fingerprint + base_sha).encode("ascii"))
    review = ScopedQualityReview(contract, run_id,
                                  (JudgeBinding("structural-check", "deterministic-text-checker", "exact-lines-v1"),),
                                  reference_sha=base_sha)
    before = review.submit(base_sha, _observations(plan, contract, reference, run_id))
    if before.decision != Decision.REVIEW:
        review.submit(new_sha, _observations(plan, contract, candidate, run_id))
    return {"schema": "apex.text-review.v1", "plan_sha256": plan.fingerprint,
            "reference_sha256": base_sha, "candidate_sha256": new_sha,
            "candidate_evaluated": len(review.history) == 2,
            "retained_sha256": review.best.candidate if review.best else None,
            "decision": review.terminal.value if review.terminal else None,
            "rounds": [{"candidate": row.candidate, "scores": dict(row.scores),
                        "retained": row.retained, "decision": row.decision.value,
                        "reasons": list(row.reasons)} for row in review.history],
            "scope": "exact text lines and character count only; human review required"}
