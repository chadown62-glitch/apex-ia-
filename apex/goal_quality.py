"""Experimental, pure quality gate for a single authorized APEX objective.

This module evaluates already-produced artefacts. It does not execute tools,
call models, change permissions, promote skills or complete a Mission.
The host supplies independently obtained, trusted evidence, one round at a time.
"""
from __future__ import annotations

import hashlib
from dataclasses import dataclass
from enum import StrEnum


class Level(StrEnum):
    STANDARD = "standard"
    ADVANCED = "advanced"
    EXPERT = "expert"


class Decision(StrEnum):
    IMPROVE = "improve"
    REVIEW = "review"
    BLOCKED = "blocked"
    STAGNATED = "stagnated"
    BUDGET = "budget"
    CANCELLED = "cancelled"


def _label(value: str) -> None:
    if not isinstance(value, str) or not value.strip() or len(value) > 160:
        raise ValueError("invalid identifier")


def _score(value: int) -> None:
    if type(value) is not int or not 0 <= value <= 100:
        raise ValueError("score must be an integer in [0, 100]")


def _digest(value: str) -> None:
    if not isinstance(value, str) or len(value) != 64 or any(c not in "0123456789abcdef" for c in value):
        raise ValueError("invalid SHA-256")


def artefact_digest(content: bytes) -> str:
    return hashlib.sha256(content).hexdigest()


@dataclass(frozen=True)
class Criterion:
    name: str
    minimum: int
    judges: tuple[str, ...]

    def __post_init__(self) -> None:
        _label(self.name)
        _score(self.minimum)
        if not isinstance(self.judges, tuple) or not self.judges:
            raise ValueError("at least one named judge required")
        for judge in self.judges:
            _label(judge)
        if len(set(self.judges)) != len(self.judges):
            raise ValueError("duplicate judge")


@dataclass(frozen=True)
class Contract:
    objective: str
    level: Level
    criteria: tuple[Criterion, ...]
    max_rounds: int
    stagnation_limit: int

    def __post_init__(self) -> None:
        if not isinstance(self.objective, str) or not self.objective.strip() or len(self.objective) > 16000:
            raise ValueError("invalid objective")
        if not isinstance(self.level, Level):
            raise ValueError("invalid level")
        if not isinstance(self.criteria, tuple) or not self.criteria:
            raise ValueError("criteria required")
        if any(not isinstance(c, Criterion) for c in self.criteria):
            raise ValueError("invalid criterion")
        if len({c.name for c in self.criteria}) != len(self.criteria):
            raise ValueError("duplicate criterion")
        threshold, panel = {
            Level.STANDARD: (70, 1),
            Level.ADVANCED: (85, 2),
            Level.EXPERT: (95, 2),
        }[self.level]
        if any(c.minimum < threshold or len(c.judges) < panel for c in self.criteria):
            raise ValueError("criterion weaker than chosen level")
        if type(self.max_rounds) is not int or not 1 <= self.max_rounds <= 50:
            raise ValueError("round budget must be in [1, 50]")
        if type(self.stagnation_limit) is not int or not 1 <= self.stagnation_limit <= self.max_rounds:
            raise ValueError("invalid stagnation limit")


@dataclass(frozen=True)
class Report:
    candidate: str
    criterion: str
    judge: str
    score: int | None
    evidence_ref: str

    def __post_init__(self) -> None:
        _digest(self.candidate)
        _label(self.criterion)
        _label(self.judge)
        _label(self.evidence_ref)
        if self.score is not None:
            _score(self.score)


@dataclass(frozen=True)
class Round:
    candidate: str
    scores: tuple[tuple[str, int], ...]
    reasons: tuple[str, ...]
    retained: bool
    decision: Decision
    reports: tuple[Report, ...] = ()


class GoalGate:
    """Bounded, artefact-only decision ledger; all candidate work occurs outside it.

    A nominal panel is not proof of actual model independence. The caller must
    authenticate report producers and verify evidence before entering reports.
    Advisory critic feedback is deliberately outside numeric acceptance.
    """

    def __init__(self, contract: Contract) -> None:
        self._contract = contract
        self._rounds: list[Round] = []
        self._best: Round | None = None
        self._stale = 0
        self._terminal: Decision | None = None

    @property
    def contract(self) -> Contract:
        return self._contract

    @property
    def history(self) -> tuple[Round, ...]:
        return tuple(self._rounds)

    @property
    def best(self) -> Round | None:
        return self._best

    @property
    def terminal(self) -> Decision | None:
        return self._terminal

    def cancel(self) -> None:
        if self._terminal is None:
            self._terminal = Decision.CANCELLED

    def submit(self, candidate: str, reports: tuple[Report, ...]) -> Round:
        if self._terminal is not None:
            raise RuntimeError("gate closed; human review required")
        _digest(candidate)
        expected = {(c.name, j) for c in self.contract.criteria for j in c.judges}
        seen: dict[tuple[str, str], Report] = {}
        for report in reports:
            key = (report.criterion, report.judge)
            if report.candidate != candidate or key not in expected or key in seen:
                return self._finish(candidate, (), ("invalid or mismatched evidence",),
                                    False, Decision.BLOCKED)
            seen[key] = report
        if seen.keys() != expected or any(r.score is None for r in seen.values()):
            return self._finish(candidate, (), ("missing or unknown evidence",),
                                False, Decision.BLOCKED)
        if any(r.candidate == candidate for r in self._rounds):
            return self._finish(candidate, (), ("candidate already evaluated",),
                                False, Decision.IMPROVE)
        scores = tuple(
            (c.name, min(self._known_score(seen[c.name, j]) for j in c.judges))
            for c in self.contract.criteria
        )
        current = dict(scores)
        previous = dict(self._best.scores) if self._best is not None else {}
        prior_reports = self._best.reports if self._best is not None else ()
        regressions = tuple(
            f"{r.criterion}/{r.judge}" for r in prior_reports
            if self._known_score(seen[r.criterion, r.judge]) < self._known_score(r)
        )
        deficits = tuple(f"{c.name}: {current[c.name]}/{c.minimum}" for c in self.contract.criteria
                         if current[c.name] < c.minimum)
        if regressions:
            return self._finish(candidate, scores,
                                tuple(f"regression: {name}" for name in regressions) + deficits,
                                False, Decision.IMPROVE, reports)
        improved = not previous or any(
            self._known_score(seen[r.criterion, r.judge]) > self._known_score(r)
            for r in prior_reports
        )
        if not deficits:
            return self._finish(candidate, scores, (), improved, Decision.REVIEW, reports)
        return self._finish(candidate, scores, deficits, improved, Decision.IMPROVE, reports)

    @staticmethod
    def _known_score(report: Report) -> int:
        if report.score is None:
            raise ValueError("unknown score")
        return report.score

    def _finish(
        self, candidate: str, scores: tuple[tuple[str, int], ...], reasons: tuple[str, ...],
        retained: bool, decision: Decision, reports: tuple[Report, ...] = (),
    ) -> Round:
        self._stale = 0 if retained else self._stale + 1
        if decision == Decision.IMPROVE:
            if len(self._rounds) + 1 >= self.contract.max_rounds:
                decision = Decision.BUDGET
            elif self._stale >= self.contract.stagnation_limit:
                decision = Decision.STAGNATED
        result = Round(candidate, scores, reasons, retained, decision, reports)
        if retained:
            self._best = result
        self._rounds.append(result)
        if decision != Decision.IMPROVE:
            self._terminal = decision
        return result
