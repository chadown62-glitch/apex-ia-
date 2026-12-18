"""Scoped quality observations for APEX's transversal quality gate.

Pure validation and scoring only. No model calls, task execution, persistence,
or cryptographic authentication. Trusted callers must authenticate observations
and retrieve actual evidence before submitting it.
"""
from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass

from apex.goal_quality import Contract, Decision, GoalGate, Report, Round


def contract_digest(contract: Contract) -> str:
    """Canonical commitment to objective, requirements and iteration limits."""
    payload = {
        "schema": "apex.goal-contract.v1",
        "objective": contract.objective,
        "level": contract.level.value,
        "criteria": [
            {"name": c.name, "minimum": c.minimum, "judges": sorted(c.judges)}
            for c in sorted(contract.criteria, key=lambda criterion: criterion.name)
        ],
        "max_rounds": contract.max_rounds,
        "stagnation_limit": contract.stagnation_limit,
    }
    encoded = json.dumps(payload, sort_keys=True, ensure_ascii=True, separators=(",", ":"))
    return hashlib.sha256(encoded.encode("ascii")).hexdigest()


def _sha(value: str) -> None:
    if not isinstance(value, str) or len(value) != 64 or any(c not in "0123456789abcdef" for c in value):
        raise ValueError("invalid digest")


def _identifier(value: str) -> None:
    if not isinstance(value, str) or not value.strip() or len(value) > 160:
        raise ValueError("invalid identifier")


@dataclass(frozen=True)
class JudgeBinding:
    judge: str
    source: str
    protocol: str

    def __post_init__(self) -> None:
        _identifier(self.judge)
        _identifier(self.source)
        _identifier(self.protocol)


@dataclass(frozen=True)
class Observation:
    run_id: str
    contract_sha: str
    source: str
    protocol: str
    evidence_sha: str
    report: Report

    def __post_init__(self) -> None:
        _identifier(self.run_id)
        _sha(self.contract_sha)
        _identifier(self.source)
        _identifier(self.protocol)
        _sha(self.evidence_sha)
        if not isinstance(self.report, Report):
            raise ValueError("invalid report")


class ScopedQualityReview:
    """Validate observations against a frozen run and predeclared judge panel.

    Distinct labels and evidence digests reject obvious duplicated sources but
    do not establish actual independence. Source identities must be verified
    outside this module; the assertions here are not signatures.
    """

    def __init__(
        self, contract: Contract, run_id: str, panel: tuple[JudgeBinding, ...],
        *, reference_sha: str,
    ) -> None:
        _identifier(run_id)
        _sha(reference_sha)
        if not isinstance(panel, tuple) or any(not isinstance(p, JudgeBinding) for p in panel):
            raise ValueError("invalid panel")
        required = {j for c in contract.criteria for j in c.judges}
        bindings = {binding.judge: binding for binding in panel}
        if len(bindings) != len(panel) or bindings.keys() != required:
            raise ValueError("panel does not match contract")
        for criterion in contract.criteria:
            sources = {bindings[j].source for j in criterion.judges}
            if len(sources) != len(criterion.judges):
                raise ValueError("judge source duplicated within criterion")
        self._gate = GoalGate(contract)
        self._run_id = run_id
        self._contract_sha = contract_digest(contract)
        self._reference_sha = reference_sha
        self._bindings = bindings
        self._observations: list[tuple[Observation, ...]] = []

    @property
    def contract_sha(self) -> str:
        return self._contract_sha

    @property
    def terminal(self) -> Decision | None:
        return self._gate.terminal

    @property
    def history(self) -> tuple[Round, ...]:
        return self._gate.history

    @property
    def best(self) -> Round | None:
        return self._gate.best

    @property
    def observations(self) -> tuple[tuple[Observation, ...], ...]:
        return tuple(self._observations)

    def cancel(self) -> None:
        self._gate.cancel()

    def submit(self, candidate: str, observations: tuple[Observation, ...]) -> Round:
        if self.terminal is not None:
            raise RuntimeError("quality review closed")
        _sha(candidate)
        if not isinstance(observations, tuple) or any(not isinstance(o, Observation) for o in observations):
            raise ValueError("observations must be immutable records")
        valid = not (not self.history and candidate != self._reference_sha)
        evidence_per_criterion: set[tuple[str, str]] = set()
        for o in observations:
            binding = self._bindings.get(o.report.judge)
            evidence_key = (o.report.criterion, o.evidence_sha)
            if (
                o.run_id != self._run_id or o.contract_sha != self._contract_sha
                or binding is None or o.source != binding.source or o.protocol != binding.protocol
                or o.report.candidate != candidate or evidence_key in evidence_per_criterion
            ):
                valid = False
            evidence_per_criterion.add(evidence_key)
        # Empty evidence fails closed in GoalGate, without injecting a score.
        result = self._gate.submit(candidate, tuple(o.report for o in observations) if valid else ())
        self._observations.append(observations)
        return result
