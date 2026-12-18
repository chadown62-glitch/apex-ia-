"""Pure, evidence-scoped readiness summary for the 50 approved proposals.

The register reports declared observations, not cryptographic authentication;
a trusted reviewer must verify the attached evidence before declaring release.
No inference, action execution, training, or release automation.
"""
from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum


PROPOSALS = frozenset(f"APEX-RD-{i:03d}" for i in range(1, 51))
FIRST_BATCH = frozenset(f"APEX-RD-{i:03d}" for i in (
    8, 9, 12, 15, 16, 17, 20, 21, 22, 24, 25, 26, 27,
    29, 30, 32, 33, 35, 36, 37, 40, 46, 47, 48, 50,
))


class Result(StrEnum):
    REAL_PASS = "real_pass"
    REAL_FAIL = "real_fail"
    SIMULATED = "simulated"
    NOT_RUN = "not_run"


@dataclass(frozen=True)
class Scope:
    build: str
    environment: str
    model: str

    def __post_init__(self) -> None:
        for token in (self.build, self.environment, self.model):
            if not isinstance(token, str) or not token.strip() or len(token) > 160:
                raise ValueError("invalid scope")


@dataclass(frozen=True)
class Evidence:
    proposal: str
    scope: Scope
    result: Result
    evidence_ref: str
    reviewed: bool = False

    def __post_init__(self) -> None:
        if self.proposal not in PROPOSALS:
            raise ValueError("unknown proposal")
        if not isinstance(self.scope, Scope) or not isinstance(self.result, Result):
            raise ValueError("invalid observation")
        if type(self.reviewed) is not bool:
            raise ValueError("invalid review flag")
        if not isinstance(self.evidence_ref, str) or not self.evidence_ref.strip() or len(self.evidence_ref) > 256:
            raise ValueError("missing evidence reference")
        if self.reviewed and self.result != Result.REAL_PASS:
            raise ValueError("only real pass can be accepted")


def summarize(scope: Scope, entries: tuple[Evidence, ...]) -> dict[str, object]:
    if not isinstance(scope, Scope) or not isinstance(entries, tuple):
        raise ValueError("invalid register")
    states: dict[str, str] = dict.fromkeys(PROPOSALS, "not_run")
    seen: set[str] = set()
    for entry in entries:
        if not isinstance(entry, Evidence) or entry.scope != scope:
            raise ValueError("evidence scope mismatch")
        if entry.proposal in seen:
            raise ValueError("duplicate observation; resolve outside register")
        seen.add(entry.proposal)
        states[entry.proposal] = (
            "reviewed_real_pass" if entry.result == Result.REAL_PASS and entry.reviewed else entry.result.value
        )
    verified = {p for p, s in states.items() if s == "reviewed_real_pass"}
    return {
        "schema": "apex.qualification-register.v1",
        "scope": {"build": scope.build, "environment": scope.environment, "model": scope.model},
        "target_total": len(PROPOSALS),
        "first_batch_target": len(FIRST_BATCH),
        "declared_reviewed_real_pass_total": len(verified),
        "declared_reviewed_real_pass_first_batch": len(verified & FIRST_BATCH),
        "statuses": dict(sorted(states.items())),
        "note": "Review flags and evidence references are caller declarations, not authenticated here.",
    }
