"""Immutable manifest for a manually authorized, external fine-tuning candidate.

This validates metadata and compatibility claims only. It never trains, loads,
activates, merges or downloads weights. Digest and licence claims must be
verified against actual files and permissions by the caller.
"""
from __future__ import annotations

import hashlib
import json
from dataclasses import asdict, dataclass
from enum import StrEnum


class Method(StrEnum):
    LORA = "lora"
    QLORA = "qlora"


def _digest(value: str) -> None:
    if not isinstance(value, str) or len(value) != 64 or any(c not in "0123456789abcdef" for c in value):
        raise ValueError("invalid sha256")


def _name(value: str) -> None:
    if not isinstance(value, str) or not value.strip() or len(value) > 160:
        raise ValueError("invalid identity")


@dataclass(frozen=True)
class AdapterPlan:
    base_model: str
    base_revision_sha: str
    licence: str
    method: Method
    train_sha: str
    validation_sha: str
    test_sha: str
    rank: int
    alpha: int
    context_tokens: int
    max_steps: int

    def __post_init__(self) -> None:
        _name(self.base_model)
        _name(self.licence)
        for sha in (self.base_revision_sha, self.train_sha, self.validation_sha, self.test_sha):
            _digest(sha)
        if len({self.train_sha, self.validation_sha, self.test_sha}) != 3:
            raise ValueError("partition digests must differ")
        if not isinstance(self.method, Method):
            raise ValueError("unsupported method")
        if type(self.rank) is not int or not 1 <= self.rank <= 256:
            raise ValueError("invalid rank")
        if type(self.alpha) is not int or not 1 <= self.alpha <= 1024:
            raise ValueError("invalid alpha")
        if type(self.context_tokens) is not int or not 128 <= self.context_tokens <= 131072:
            raise ValueError("invalid context")
        if type(self.max_steps) is not int or not 1 <= self.max_steps <= 100000:
            raise ValueError("invalid step budget")

    @property
    def fingerprint(self) -> str:
        data = {"schema": "apex.adapter-plan.v1", **asdict(self)}
        return hashlib.sha256(json.dumps(data, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


@dataclass(frozen=True)
class AdapterCandidate:
    plan_sha: str
    adapter_sha: str
    base_revision_sha: str

    def __post_init__(self) -> None:
        for sha in (self.plan_sha, self.adapter_sha, self.base_revision_sha):
            _digest(sha)
        if self.adapter_sha == self.base_revision_sha:
            raise ValueError("adapter must be separate from base")

    def matches(self, plan: AdapterPlan) -> bool:
        return self.plan_sha == plan.fingerprint and self.base_revision_sha == plan.base_revision_sha
