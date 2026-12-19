"""Paired lexical/vector/hybrid recall evaluation on authorized labelled snapshots."""
from __future__ import annotations

from collections import Counter
from dataclasses import dataclass
from datetime import datetime

from apex.memory.model import MemoryRecord, MemoryRelation
from apex.memory_context import LEXICAL_PROTOCOL, select_context
from apex.memory_recall_eval import RecallExpectation, evaluate_recall
from apex.memory_vector_context import EmbeddingBatch, select_vector_context
from apex.memory_vector_context import _digest


@dataclass(frozen=True)
class RecallCase:
    expectation: RecallExpectation
    records: tuple[MemoryRecord, ...]
    relations: tuple[MemoryRelation, ...]
    domain: str
    query: str
    now: datetime
    embeddings: EmbeddingBatch | None


def _paired(reference: dict, candidate: dict) -> dict:
    counts = Counter()
    rows = []
    for a, b in zip(reference["cases"], candidate["cases"], strict=True):
        if a["case"] != b["case"]:
            raise ValueError("case identities differ")
        x, y = a["status"], b["status"]
        if "UNKNOWN" in (x, y):
            category = "unknown"
        elif x == y:
            category = "unchanged_pass" if x == "PASS" else "unchanged_fail"
        else:
            category = "gain" if y == "PASS" else "regression"
        counts[category] += 1
        rows.append({"case": a["case"], "lexical": x, "candidate": y, "category": category})
    return {"counts": {key: counts[key] for key in
                        ("unchanged_pass", "unchanged_fail", "gain", "regression", "unknown")},
            "cases": rows,
            "complete": counts["unknown"] == 0,
            "net_exact_case_delta": None if counts["unknown"] else counts["gain"] - counts["regression"]}


def compare_memory_modes(cases: tuple[RecallCase, ...], *, embedding_model: str,
                         embedding_revision_sha256: str, min_similarity: float = .5,
                         hybrid_weight: float = .6, char_budget: int = 4096,
                         max_items: int = 5) -> dict:
    """Compare fixed inputs; never substitute lexical results for missing vectors.

    Caller must independently authorize complete inputs and label relevant/forbidden
    record IDs. This is a retrieval diagnostic, not permission enforcement.
    """
    if (not isinstance(cases, tuple) or not 1 <= len(cases) <= 256
            or not isinstance(embedding_model, str) or not embedding_model.strip()
            or len(embedding_model) > 160 or not embedding_model.isprintable()
            or not _digest(embedding_revision_sha256)
            or type(hybrid_weight) not in (int, float) or not 0 < hybrid_weight < 1
            or type(min_similarity) not in (int, float) or not 0 < min_similarity <= 1):
        raise ValueError("invalid recall experiment")
    if any(not isinstance(case, RecallCase)
           or not isinstance(case.expectation, RecallExpectation)
           or len(case.expectation.case_id) > 160 or not case.expectation.case_id.isprintable()
           or not isinstance(case.records, tuple) or not isinstance(case.relations, tuple)
           for case in cases):
        raise ValueError("invalid recall case")
    if (sum(len(c.records) for c in cases) > 10000
            or sum(len(c.relations) for c in cases) > 20000):
        raise ValueError("aggregate snapshot bound exceeded")
    expectations = tuple(case.expectation for case in cases)
    if len({case.case_id for case in expectations}) != len(expectations):
        raise ValueError("duplicate recall case")
    for case in cases:
        embeddings = case.embeddings
        if embeddings is not None and (
            not isinstance(embeddings, EmbeddingBatch)
            or embeddings.model != embedding_model
            or embeddings.model_revision_sha256 != embedding_revision_sha256
        ):
            raise ValueError("embedding model/revision mismatch between cases")

    modes: dict[str, dict] = {key: {} for key in ("lexical", "vector", "hybrid")}
    diagnostics = []
    for case in sorted(cases, key=lambda row: row.expectation.case_id):
        case_id = case.expectation.case_id
        options = {"domain": case.domain, "query": case.query, "now": case.now,
                   "char_budget": char_budget, "max_items": max_items}
        lexical = select_context(case.records, case.relations, **options)
        modes["lexical"][case_id] = lexical
        if lexical.status == "AMBIGUOUS_SNAPSHOT":
            diagnostics.append({"case": case_id, "vector_input": "AMBIGUOUS_SNAPSHOT"})
            continue
        if case.embeddings is None:
            diagnostics.append({"case": case_id, "vector_input": "MISSING"})
            continue
        # Both selectors consume the same immutable caller-supplied batch. A
        # rejected vector input is unknown in both, not an observed miss.
        try:
            vector = select_vector_context(case.records, case.relations, **options,
                                           embeddings=case.embeddings, min_similarity=min_similarity)
            hybrid = select_vector_context(case.records, case.relations, **options,
                                           embeddings=case.embeddings, min_similarity=min_similarity,
                                           vector_weight=hybrid_weight)
        except (ValueError, TypeError, RecursionError, OverflowError):
            diagnostics.append({"case": case_id, "vector_input": "INVALID"})
            continue
        modes["vector"][case_id] = vector
        modes["hybrid"][case_id] = hybrid
        diagnostics.append({"case": case_id, "vector_input": "DECLARED_VALID"})
    results = {name: evaluate_recall(expectations, selected) for name, selected in modes.items()}
    return {
        "schema": "apex.memory-mode-eval.v3",
        "embedding_model": embedding_model,
        "embedding_revision_sha256": embedding_revision_sha256,
        "settings": {"min_similarity": min_similarity, "hybrid_weight": hybrid_weight,
                     "hybrid_protocol": "cosine-gated-rerank-v2",
                     "lexical_protocol": LEXICAL_PROTOCOL,
                     "char_budget": char_budget, "max_items": max_items},
        "cases_total": len(cases),
        "modes": results,
        "paired": {name: _paired(results["lexical"], results[name]) for name in ("vector", "hybrid")},
        "diagnostics": diagnostics,
        "production_qualified": False,
        "note": "Caller-supplied snapshots, labels and vector declarations; measures retrieval, not answer correctness, model identity or access control.",
    }
