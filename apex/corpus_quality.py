"""Pure corpus admission and deterministic grouped split for local research.

Only examples supplied by an authorized caller are processed; no data
collection or model training. Licence/provenance labels are assertions,
not verification of legal rights.
"""
from __future__ import annotations

import hashlib
import json
import unicodedata
from dataclasses import dataclass


def _clean(text: str, *, limit: int) -> str:
    if not isinstance(text, str) or not text.strip() or len(text) > limit:
        raise ValueError("invalid or empty text")
    return " ".join(unicodedata.normalize("NFC", text).split())


def _hash(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


@dataclass(frozen=True)
class Example:
    prompt: str
    answer: str
    group: str
    source: str
    licence: str

    def __post_init__(self) -> None:
        _clean(self.prompt, limit=32000)
        _clean(self.answer, limit=32000)
        for label in (self.group, self.source, self.licence):
            _clean(label, limit=256)

    @property
    def prompt_key(self) -> str:
        # Whitespace/Unicode equivalent prompts are considered duplicates.
        return _hash(_clean(self.prompt, limit=32000).casefold())

    @property
    def content_key(self) -> str:
        return _hash(json.dumps([self.prompt, self.answer, self.group, self.source, self.licence],
                                ensure_ascii=True, separators=(",", ":")))


@dataclass(frozen=True)
class CorpusSplit:
    train: tuple[Example, ...]
    validation: tuple[Example, ...]
    test: tuple[Example, ...]

    def summary(self) -> dict[str, object]:
        groups = {}
        for name, examples in (("train", self.train), ("validation", self.validation), ("test", self.test)):
            groups[name] = {
                "count": len(examples),
                "groups": len({_clean(e.group, limit=256).casefold() for e in examples}),
                "sha256": _hash(json.dumps([e.content_key for e in examples], separators=(",", ":"))),
            }
        return {"schema": "apex.corpus-split.v1", "partitions": groups}


def split_corpus(
    examples: tuple[Example, ...], *, seed: int,
    validation_percent: int = 20, test_percent: int = 20,
) -> CorpusSplit:
    """Fail closed on duplicate prompt, cross-group aliases, or empty split.

    Whole caller-declared groups stay together; semantic paraphrase leakage
    and factual quality require independent review.
    """
    if not isinstance(examples, tuple) or not 3 <= len(examples) <= 100000:
        raise ValueError("3–100000 immutable examples required")
    if type(seed) is not int:
        raise ValueError("integer seed required")
    if (
        type(validation_percent) is not int or type(test_percent) is not int
        or not 1 <= validation_percent <= 49 or not 1 <= test_percent <= 49
        or validation_percent + test_percent >= 100
    ):
        raise ValueError("invalid proportions")
    seen: set[str] = set()
    grouped: dict[str, list[Example]] = {}
    for example in examples:
        if not isinstance(example, Example):
            raise ValueError("invalid example")
        if example.prompt_key in seen:
            raise ValueError("duplicate or conflicting prompt")
        seen.add(example.prompt_key)
        group = _clean(example.group, limit=256).casefold()
        grouped.setdefault(group, []).append(example)
    if len(grouped) < 3:
        raise ValueError("at least three distinct groups required")
    order = sorted(grouped, key=lambda group: (_hash(f"{seed}:{group}"), group))
    n = len(order)
    n_test = max(1, n * test_percent // 100)
    n_validation = max(1, n * validation_percent // 100)
    if n_test + n_validation >= n:
        raise ValueError("empty train partition")

    def build(keys: list[str]) -> tuple[Example, ...]:
        return tuple(sorted((e for key in keys for e in grouped[key]), key=lambda e: e.content_key))

    return CorpusSplit(
        train=build(order[n_test + n_validation:]),
        validation=build(order[n_test:n_test + n_validation]),
        test=build(order[:n_test]),
    )
