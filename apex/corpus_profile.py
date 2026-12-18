"""Aggregate profile of an explicitly reviewed, digest-bound local corpus.

Character lengths are not token estimates. Counts of declared sources and
licences do not verify either. No raw text, label, or training action is exported.
"""
from __future__ import annotations

from collections import defaultdict
from statistics import median

from apex.adapter_manifest import AdapterPlan
from apex.corpus_preflight import verify_corpus
from apex.corpus_quality import CorpusSplit, _clean, _hash


def profile_corpus(plan: AdapterPlan, split: CorpusSplit, *, max_characters: int) -> dict:
    if type(max_characters) is not int or not 1 <= max_characters <= 64000:
        raise ValueError("specify a character threshold between 1 and 64000")
    integrity = verify_corpus(split, plan)
    parts = {}
    answer_partitions = defaultdict(set)
    sources, licences = set(), set()
    for name in ("train", "validation", "test"):
        rows = getattr(split, name)
        lengths = [len(row.prompt) + len(row.answer) for row in rows]
        local_sources = {_clean(row.source, limit=256).casefold() for row in rows}
        local_licences = {_clean(row.licence, limit=256).casefold() for row in rows}
        sources.update(local_sources)
        licences.update(local_licences)
        partners = set()
        for row in rows:
            key = _hash(_clean(row.answer, limit=32000).casefold())
            partners.add(key)
            answer_partitions[key].add(name)
        parts[name] = {
            "examples": len(rows),
            "declared_distinct_sources": len(local_sources),
            "declared_distinct_licences": len(local_licences),
            "min_characters": min(lengths),
            "median_characters": median(lengths),
            "max_characters": max(lengths),
            "examples_above_threshold": sum(length > max_characters for length in lengths),
            "distinct_normalized_answers": len(partners),
        }
    return {
        "schema": "apex.corpus-profile.v1",
        "plan_sha256": integrity["plan_sha256"],
        "partition_integrity": True,
        "max_characters_threshold": max_characters,
        "partitions": parts,
        "examples_total": sum(p["examples"] for p in parts.values()),
        "declared_distinct_sources": len(sources),
        "declared_distinct_licences": len(licences),
        "normalized_answer_values_shared_between_partitions": sum(
            len(names) > 1 for names in answer_partitions.values()
        ),
        "licences_verified": False,
        "semantic_leakage_verified": False,
        "tokenizer_budget_verified": False,
        "training_authorized": False,
        "note": "Descriptive character lengths and normalized exact answer reuse; not a tokenizer, semantic leakage test or permission check.",
    }
