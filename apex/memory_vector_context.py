"""Read-only hybrid ranking over a complete, already authorized snapshot.

Vectors are explicitly supplied and content/query bound. They are declarations,
not authenticated embeddings. This module does not collect data, call an
embedding service, grant access, persist records or promote memory.
"""
from __future__ import annotations

import hashlib
import math
from dataclasses import dataclass, field
from datetime import datetime

from apex.memory.model import MemoryRecord, MemoryRelation
from apex.memory_context import (
    ContextSelection, _eligible_context, _pack_context, _tokens, _validate_request,
)

_MAX_DIMENSION = 2048
_MAX_COORDINATES = 2_000_000


def text_digest(text: str) -> str:
    """Hash exact UTF-8 bytes, not normalized text."""
    if not isinstance(text, str):
        raise ValueError("text required")
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _digest(value: str) -> bool:
    return isinstance(value, str) and len(value) == 64 and all(c in "0123456789abcdef" for c in value)


def _normalized(vector: tuple[float, ...], dimension: int) -> tuple[float, ...]:
    if (not isinstance(vector, tuple) or len(vector) != dimension
            or not 1 <= dimension <= _MAX_DIMENSION):
        raise ValueError("invalid vector dimension")
    if any(type(x) not in (int, float) or not -1e6 <= x <= 1e6 or not math.isfinite(x)
           for x in vector):
        raise ValueError("invalid vector coordinate")
    norm = math.hypot(*vector)
    if norm <= 0 or not math.isfinite(norm):
        raise ValueError("zero or invalid vector norm")
    return tuple(x / norm for x in vector)


@dataclass(frozen=True)
class RecordVector:
    record_id: str
    content_sha256: str
    vector: tuple[float, ...]


@dataclass(frozen=True)
class EmbeddingBatch:
    model: str
    model_revision_sha256: str
    query_sha256: str
    query_vector: tuple[float, ...]
    records: tuple[RecordVector, ...]


@dataclass(frozen=True)
class PreparedEmbeddingInput:
    record_id: str
    content_sha256: str
    text: str = field(repr=False)


@dataclass(frozen=True)
class PreparedEmbeddingInputs:
    status: str
    query_sha256: str
    records: tuple[PreparedEmbeddingInput, ...]
    used_chars: int


def prepare_embedding_inputs(
    records: tuple[MemoryRecord, ...], relations: tuple[MemoryRelation, ...],
    *, domain: str, query: str, now: datetime,
    char_budget: int = 100000, max_items: int = 100,
) -> PreparedEmbeddingInputs:
    """Prepare complete bounded inputs for an already authorized local caller.

    No input is sent to any runtime. Return no record text rather than a partial
    batch if the complete eligible set exceeds either budget.
    """
    _validate_request(domain, query, now, char_budget, max_items)
    query_sha = text_digest(query)
    eligible = _eligible_context(records, relations, domain=domain, now=now)
    if eligible is None:
        return PreparedEmbeddingInputs("AMBIGUOUS_SNAPSHOT", query_sha, (), 0)
    if not eligible:
        return PreparedEmbeddingInputs("ABSTAIN", query_sha, (), 0)
    # Count query, query digest, record IDs, content digests and complete text.
    used = len(query) + len(query_sha) + sum(
        len(item.record_id) + 64 + len(item.content) for item in eligible)
    if len(eligible) > max_items or used > char_budget:
        return PreparedEmbeddingInputs("BUDGET_EXCEEDED", query_sha, (), 0)
    inputs = tuple(PreparedEmbeddingInput(item.record_id, text_digest(item.content), item.content)
                   for item in sorted(eligible, key=lambda x: x.record_id))
    return PreparedEmbeddingInputs("READY", query_sha, inputs, used)


def select_vector_context(
    records: tuple[MemoryRecord, ...],
    relations: tuple[MemoryRelation, ...],
    *,
    domain: str,
    query: str,
    now: datetime,
    embeddings: EmbeddingBatch,
    min_similarity: float = 0.5,
    vector_weight: float = 1.0,
    char_budget: int = 4096,
    max_items: int = 5,
) -> ContextSelection:
    """Rank eligible verified records by cosine or bounded lexical/vector mix.

    vector_weight=1 is vector-only; lower positive weights permit lexical
    overlap to re-rank vector hits only. Cosine must meet the threshold in
    both modes; lexical overlap cannot admit a below-threshold record.
    Every eligible record must have exactly one current embedding and
    embeddings for ineligible records are refused. No silent fallback when
    embeddings are incomplete or stale. Use select_context for lexical-only.
    """
    _validate_request(domain, query, now, char_budget, max_items)
    if (type(min_similarity) not in (int, float) or not 0 < min_similarity <= 1
            or type(vector_weight) not in (int, float) or not 0 < vector_weight <= 1):
        raise ValueError("invalid similarity threshold or weight")
    eligible = _eligible_context(records, relations, domain=domain, now=now)
    if eligible is None:
        return ContextSelection("AMBIGUOUS_SNAPSHOT", (), 0)
    if (not isinstance(embeddings, EmbeddingBatch) or not isinstance(embeddings.model, str)
            or not embeddings.model.strip() or len(embeddings.model) > 160
            or not embeddings.model.isprintable() or not _digest(embeddings.model_revision_sha256)
            or embeddings.query_sha256 != text_digest(query)
            or not isinstance(embeddings.query_vector, tuple)
            or not isinstance(embeddings.records, tuple)
            or len(embeddings.records) != len(eligible)):
        raise ValueError("invalid or incomplete embedding batch")
    dimension = len(embeddings.query_vector)
    if not 1 <= dimension <= _MAX_DIMENSION or dimension * (len(eligible) + 1) > _MAX_COORDINATES:
        raise ValueError("embedding batch exceeds coordinate bound")
    q = _normalized(embeddings.query_vector, dimension)
    by_id = {item.record_id: item for item in eligible}
    vectors = {}
    for entry in embeddings.records:
        if (not isinstance(entry, RecordVector) or not isinstance(entry.record_id, str)
                or entry.record_id not in by_id or entry.record_id in vectors
                or entry.content_sha256 != text_digest(by_id[entry.record_id].content)):
            raise ValueError("unknown, duplicate or stale embedding")
        vectors[entry.record_id] = _normalized(entry.vector, dimension)
    query_terms = _tokens(query)
    ranked = []
    for item in eligible:
        cosine = min(1.0, max(-1.0, math.fsum(a*b for a, b in zip(q, vectors[item.record_id], strict=True))))
        if cosine < min_similarity:
            continue
        lexical = len(query_terms & _tokens(item.content)) / len(query_terms) if query_terms else 0.0
        score = vector_weight * cosine + (1 - vector_weight) * lexical
        ranked.append((-score, item.record_id, item))
    return _pack_context(tuple(item for _, _, item in sorted(ranked)), char_budget, max_items)
