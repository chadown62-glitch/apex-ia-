"""Measure raw segment token counts with a digest-bound local tokenizer artifact.

This is not model compatibility, chat-template accounting, or authorization to train.
The optional native tokenizer backend must already be installed.
"""
from __future__ import annotations

import hashlib
from pathlib import Path
from statistics import median

from apex.adapter_manifest import AdapterPlan, _digest
from apex.corpus_preflight import verify_corpus
from apex.corpus_quality import CorpusSplit

TOKENIZER_LIMIT = 32 * 1024 * 1024
# The only backend version qualified by the native CI gate (E131/E148). 1.0.0
# removed Tokenizer.encode/no_truncation/no_padding; other versions are
# refused with a distinct error instead of a misleading "could not be loaded".
SUPPORTED_TOKENIZERS_VERSION = "0.23.3"


def _load_tokenizer(path: Path, expected_sha256: str):
    _digest(expected_sha256)
    if not isinstance(path, Path) or not path.is_file():
        raise ValueError("local tokenizer file required")
    with path.open("rb") as stream:
        raw = stream.read(TOKENIZER_LIMIT + 1)
    if not raw or len(raw) > TOKENIZER_LIMIT:
        raise ValueError("invalid tokenizer artifact size")
    if hashlib.sha256(raw).hexdigest() != expected_sha256:
        raise ValueError("tokenizer digest mismatch")
    try:
        import tokenizers
        from tokenizers import Tokenizer
    except ImportError:
        raise ValueError("optional local tokenizers backend unavailable") from None
    backend_version = getattr(tokenizers, "__version__", None)
    if backend_version != SUPPORTED_TOKENIZERS_VERSION:
        raise ValueError("unsupported tokenizers backend version")
    try:
        tokenizer = Tokenizer.from_str(raw.decode("utf-8"))
        # Explicitly avoid silently shortened or padded measurements.
        tokenizer.no_truncation()
        tokenizer.no_padding()
    except Exception:
        raise ValueError("tokenizer artifact could not be loaded") from None
    return tokenizer, backend_version


def _count(tokenizer, text: str) -> int:
    try:
        ids = tokenizer.encode(text, add_special_tokens=False).ids
        n = len(ids)
    except Exception:
        # Never include an example or backend diagnostic in an exported error.
        raise ValueError("tokenizer could not encode a corpus segment") from None
    return n


def profile_tokenizer(plan: AdapterPlan, split: CorpusSplit, *, tokenizer_path: Path,
                      tokenizer_sha256: str) -> dict:
    integrity = verify_corpus(split, plan)
    tokenizer, backend_version = _load_tokenizer(tokenizer_path, tokenizer_sha256)
    parts = {}
    for part in ("train", "validation", "test"):
        lengths, zero_segments = [], 0
        for row in getattr(split, part):
            prompt = _count(tokenizer, row.prompt)
            answer = _count(tokenizer, row.answer)
            zero_segments += int(prompt == 0) + int(answer == 0)
            lengths.append(prompt + answer)
        parts[part] = {
            "examples": len(lengths),
            "min_segment_sum_tokens": min(lengths),
            "median_segment_sum_tokens": median(lengths),
            "max_segment_sum_tokens": max(lengths),
            "segment_sum_tokens_total": sum(lengths),
            "examples_above_plan_context": sum(n > plan.context_tokens for n in lengths),
            "zero_token_segments": zero_segments,
        }
    return {
        "schema": "apex.tokenizer-profile.v2",
        "plan_sha256": integrity["plan_sha256"],
        "tokenizer_sha256": tokenizer_sha256,
        "backend": "tokenizers-local-json",
        "backend_version": backend_version,
        "partition_integrity": True,
        "plan_context_tokens": plan.context_tokens,
        "partitions": parts,
        "examples_total": sum(part["examples"] for part in parts.values()),
        "examples_above_plan_context": sum(part["examples_above_plan_context"] for part in parts.values()),
        "model_tokenizer_compatibility_verified": False,
        "chat_template_accounted": False,
        "training_context_fit_verified": False,
        "training_authorized": False,
        "note": "Prompt and answer encoded separately, without special tokens, padding or truncation. "
                "Sums are not serialized chat lengths or proof of context fit.",
    }
