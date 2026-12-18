"""Opt-in BGE-M3 localhost embedding qualification using public fixtures only.

No user memory, arbitrary input, downloads, remote addresses, generated tool
calls, persistence or promotion. Server-declared local identity is not attested.
"""
from __future__ import annotations

import json
import urllib.request
from dataclasses import dataclass, replace
from datetime import datetime, timezone
from http.client import HTTPException

from apex.local_model_probe import _NoRedirect
from apex.memory.model import MemoryKind, MemoryRecord, VerificationStatus
from apex.memory_mode_eval import RecallCase, compare_memory_modes
from apex.memory_recall_eval import RecallExpectation
from apex.memory_vector_context import EmbeddingBatch, RecordVector, _digest, _normalized, text_digest

MODEL = "bge-m3:latest"
_BASE = "http://127.0.0.1:11434"
_LIMIT = 4 * 1024 * 1024
_NOW = datetime(2026, 12, 18, tzinfo=timezone.utc)


@dataclass(frozen=True)
class Fixture:
    label: str
    query: str
    documents: tuple[str, ...]
    relevant: tuple[int, ...]


FIXTURES = (
    Fixture("image-size-en", "How many pixels wide is the frame?",
            ("The sensor image width is 640 pixels.", "The sample interval is 33 milliseconds."), (0,)),
    Fixture("sample-period-en", "How much time passes between acquisitions?",
            ("The sampling period is ten milliseconds.", "The payload contains eight bytes."), (0,)),
    Fixture("image-size-fr", "Quelle est la taille de l'image ?",
            ("La résolution du capteur est de 640 par 480.", "La période de mesure est de 20 millisecondes."), (0,)),
    Fixture("unrelated-query", "What is the battery voltage?",
            ("The camera image width is 640 pixels.", "The captured frame rate is 30 per second."), ()),
)


def _inputs() -> tuple[str, ...]:
    return tuple(text for fixture in FIXTURES for text in (fixture.query, *fixture.documents))


def _unique(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate response key")
        result[key] = value
    return result


def _invalid_constant(_):
    raise ValueError("invalid numeric response")


def _request(opener, path: str, *, timeout: int, payload: dict | None = None) -> dict:
    if path not in ("/api/tags", "/api/embed"):
        raise ValueError("unsupported diagnostic route")
    body = json.dumps(payload).encode("utf-8") if payload is not None else None
    request = urllib.request.Request(_BASE + path, data=body,
                                     headers={"Accept": "application/json", "Content-Type": "application/json"},
                                     method="POST" if body is not None else "GET")
    try:
        with opener.open(request, timeout=timeout) as response:
            raw = response.read(_LIMIT + 1)
        if len(raw) > _LIMIT:
            raise ValueError("oversized response")
        data = json.loads(raw, object_pairs_hook=_unique, parse_constant=_invalid_constant)
        if not isinstance(data, dict):
            raise ValueError("invalid response")
        return data
    except (OSError, ValueError, HTTPException, RecursionError, OverflowError):
        raise ValueError("local embedding runtime response unavailable or invalid") from None


def _check_tag(data: dict, expected: str) -> None:
    models = data.get("models")
    if not isinstance(models, list):
        raise ValueError("invalid local model listing")
    rows = [row for row in models if isinstance(row, dict)
            and (row.get("name") == MODEL or row.get("model") == MODEL)]
    if len(rows) != 1:
        raise ValueError("exact local embedding model not uniquely available")
    row = rows[0]
    details = row.get("details")
    if (row.get("model") != MODEL or row.get("name") != MODEL or row.get("digest") != expected
            or type(row.get("size")) is not int or row["size"] <= 0
            or not isinstance(details, dict) or details.get("format") != "gguf"
            or row.get("remote_model") or row.get("remote_host")):
        raise ValueError("local embedding tag/revision or format mismatch")


def _vectors(data: dict, count: int) -> tuple[tuple[float, ...], ...]:
    rows = data.get("embeddings")
    if data.get("model") != MODEL or not isinstance(rows, list) or len(rows) != count:
        raise ValueError("embedding response identity or count mismatch")
    if not rows or not isinstance(rows[0], list):
        raise ValueError("invalid vector response")
    dimension = len(rows[0])
    if not 1 <= dimension <= 2048 or dimension * count > 2_000_000:
        raise ValueError("invalid embedding dimension")
    result = []
    for row in rows:
        if not isinstance(row, list):
            raise ValueError("invalid vector shape")
        vector = tuple(row)
        _normalized(vector, dimension)
        result.append(vector)
    return tuple(result)


def _cases(vectors: tuple[tuple[float, ...], ...], revision: str) -> tuple[RecallCase, ...]:
    cursor = 0
    cases = []
    for fixture in FIXTURES:
        query_vector = vectors[cursor]
        cursor += 1
        records, entries, relevant, forbidden = [], [], set(), set()
        for index, content in enumerate(fixture.documents):
            record_id = f"{fixture.label}-{index}"
            item = MemoryRecord.new(kind=MemoryKind.SEMANTIC, domain="fixture",
                                    content=content, source="public-synthetic-fixture",
                                    created_by="qualification-fixture",
                                    verification_status=VerificationStatus.VERIFIED,
                                    evidence_for=("synthetic-fixture-label",))
            records.append(replace(item, id=record_id, created_at=_NOW))
            entries.append(RecordVector(record_id, text_digest(content), vectors[cursor]))
            cursor += 1
            (relevant if index in fixture.relevant else forbidden).add(record_id)
        batch = EmbeddingBatch(MODEL, revision, text_digest(fixture.query), query_vector, tuple(entries))
        cases.append(RecallCase(RecallExpectation(fixture.label, frozenset(relevant), frozenset(forbidden)),
                                tuple(records), (), "fixture", fixture.query, _NOW, batch))
    return tuple(cases)


def qualify_local_embedding(*, expected_revision_sha256: str, local_runtime_confirmed: bool,
                            timeout: int = 120) -> dict:
    if (not _digest(expected_revision_sha256) or local_runtime_confirmed is not True
            or type(timeout) is not int or not 1 <= timeout <= 300):
        raise ValueError("explicit local runtime confirmation, exact digest and bounded timeout required")
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}), _NoRedirect())
    _check_tag(_request(opener, "/api/tags", timeout=timeout), expected_revision_sha256)
    texts = _inputs()
    response = _request(opener, "/api/embed", timeout=timeout,
                        payload={"model": MODEL, "input": list(texts), "truncate": False})
    vectors = _vectors(response, len(texts))
    # A tag change during the run makes the supplied embedding identity unknown.
    _check_tag(_request(opener, "/api/tags", timeout=timeout), expected_revision_sha256)
    result = compare_memory_modes(_cases(vectors, expected_revision_sha256),
                                  embedding_model=MODEL, embedding_revision_sha256=expected_revision_sha256,
                                  min_similarity=.5, hybrid_weight=.6, char_budget=4096, max_items=1)
    return {
        "schema": "apex.local-embedding-qualification.v1",
        "model": MODEL,
        "declared_model_revision_sha256": expected_revision_sha256,
        "dimension": len(vectors[0]),
        "fixture_inputs": len(texts),
        "fixture_evaluation": result,
        "production_qualified": False,
        "note": "Public synthetic inputs only; localhost runtime identity and tag are server declarations, not authenticated weights. No user memory was supplied.",
    }
