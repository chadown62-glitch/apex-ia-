"""Read-only integrity evidence for an explicitly supplied adapter byte stream.

A matching digest proves agreement with the declared digest, not a trusted
origin, tensor compatibility, licence, model quality or permission to load.
"""
from __future__ import annotations

import hashlib
import hmac
from typing import BinaryIO

from apex.adapter_manifest import AdapterCandidate, AdapterPlan

CHUNK_BYTES = 64 * 1024


def verify_adapter(stream: BinaryIO, candidate: AdapterCandidate,
                   plan: AdapterPlan, *, max_bytes: int) -> dict:
    """Hash a seekable binary stream from byte zero, without closing it."""
    if type(max_bytes) is not int or max_bytes <= 0:
        raise ValueError("positive byte budget required")
    if not isinstance(candidate, AdapterCandidate) or not isinstance(plan, AdapterPlan):
        raise ValueError("validated candidate and plan required")
    if not candidate.matches(plan):
        raise ValueError("candidate plan mismatch")
    if stream.tell() != 0:
        raise ValueError("stream must start at byte zero")

    digest = hashlib.sha256()
    size = 0
    while True:
        limit = min(CHUNK_BYTES, max_bytes - size + 1)
        chunk = stream.read(limit)
        if not isinstance(chunk, bytes) or len(chunk) > limit:
            raise ValueError("invalid binary stream response")
        if not chunk:
            break
        size += len(chunk)
        if size > max_bytes:
            raise ValueError("adapter exceeds byte budget")
        digest.update(chunk)
    if not size:
        raise ValueError("empty adapter")

    actual = digest.hexdigest()
    return {
        "schema": "apex.adapter-integrity.v1",
        "plan_sha256": plan.fingerprint,
        "base_revision_sha256": plan.base_revision_sha,
        "expected_sha256": candidate.adapter_sha,
        "actual_sha256": actual,
        "size_bytes": size,
        "digest_matches": hmac.compare_digest(actual, candidate.adapter_sha),
        "origin_verified": False,
        "format_verified": False,
        "licence_verified": False,
        "activation_authorized": False,
    }
