"""Verify partition integrity and binding to an adapter plan, without training.

The caller supplies an already authorized, reviewed corpus. No external
collection, licence verification, semantic leak detection or training occurs.
"""
from __future__ import annotations

from apex.adapter_manifest import AdapterPlan
from apex.corpus_quality import CorpusSplit, Example, _clean


def verify_corpus(split: CorpusSplit, plan: AdapterPlan) -> dict:
    if not isinstance(split, CorpusSplit) or not isinstance(plan, AdapterPlan):
        raise ValueError("corpus and adapter plan required")
    parts = (("train", split.train, plan.train_sha),
             ("validation", split.validation, plan.validation_sha),
             ("test", split.test, plan.test_sha))
    owners: dict[str, str] = {}
    seen: set[str] = set()
    count = 0
    for name, rows, _ in parts:
        if not isinstance(rows, tuple) or not rows:
            raise ValueError("all partitions must be immutable and nonempty")
        count += len(rows)
        if count > 100000:
            raise ValueError("corpus too large")
        for example in rows:
            if not isinstance(example, Example):
                raise ValueError("invalid example")
            prompt_key = example.prompt_key
            if prompt_key in seen:
                raise ValueError("duplicate prompt across or within partitions")
            seen.add(prompt_key)
            group = _clean(example.group, limit=256).casefold()
            if owners.setdefault(group, name) != name:
                raise ValueError("group leakage between partitions")
    summary = split.summary()
    for name, _, expected in parts:
        if summary["partitions"][name]["sha256"] != expected:
            raise ValueError("partition digest mismatch")
    return {"schema": "apex.corpus-preflight.v1",
            "plan_sha256": plan.fingerprint,
            "partition_integrity": True,
            "partitions": summary["partitions"],
            "scope": "exact digest, normalized duplicate and declared group checks only",
            "licences_verified": False, "semantic_leakage_verified": False,
            "training_authorized": False}
