"""Read-only integrity diagnostics for an explicitly supplied memory snapshot.

This is not a truth verifier, retrieval engine or authorization mechanism.
Callers must supply a complete, already authorized snapshot. Findings never
include stored content and never cause a write, promotion or model update.
"""
from __future__ import annotations

import math
from collections import Counter, defaultdict
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import datetime

from apex.memory.model import MemoryKind, MemoryRecord, VerificationStatus


@dataclass(frozen=True)
class Finding:
    code: str
    record_ids: tuple[str, ...]


def audit_snapshot(
    records: Iterable[MemoryRecord], *, now: datetime
) -> tuple[Finding, ...]:
    """Report inconsistencies without altering the input or resolving claims."""
    if now.utcoffset() is None:
        raise ValueError("now must be timezone aware")

    rows = list(records)
    counts = Counter(r.id for r in rows)
    # Never choose arbitrarily between records sharing an ID.
    by_id = {r.id: r for r in rows if counts[r.id] == 1}
    children: dict[str, list[str]] = defaultdict(list)
    findings: set[Finding] = set()

    def add(code: str, *ids: str) -> None:
        findings.add(Finding(code, tuple(sorted(set(ids)))))

    for r in rows:
        if counts[r.id] > 1:
            add("duplicate_id", r.id)
        if not r.content.strip() or not r.source.strip() or not r.created_by.strip():
            add("missing_provenance_or_content", r.id)
        if not math.isfinite(r.confidence) or not 0 <= r.confidence <= 1:
            add("invalid_confidence", r.id)
        if r.external_provenance and not (r.external_source or "").strip():
            add("missing_external_source", r.id)
        if set(r.evidence_for) & set(r.evidence_against):
            add("contradictory_evidence", r.id)
        if (
            r.kind == MemoryKind.SEMANTIC
            and r.verification_status == VerificationStatus.VERIFIED
            and not any(ref.strip() for ref in r.evidence_for)
        ):
            add("verified_without_evidence", r.id)
        if r.created_at.utcoffset() is None:
            add("naive_created_at", r.id)
        if r.expires_at is not None:
            if r.expires_at.utcoffset() is None:
                add("naive_expiry", r.id)
            else:
                if r.expires_at <= now:
                    add("expired", r.id)
                if r.created_at.utcoffset() is not None and r.expires_at <= r.created_at:
                    add("invalid_expiry", r.id)
        if r.supersedes_id is not None:
            children[r.supersedes_id].append(r.id)
            parent = by_id.get(r.supersedes_id)
            if counts[r.supersedes_id] > 1:
                add("ambiguous_predecessor", r.id, r.supersedes_id)
            elif parent is None:
                add("missing_predecessor", r.id)
            else:
                if (r.kind, r.domain) != (parent.kind, parent.domain):
                    add("revision_scope_mismatch", r.id, parent.id)
                if (
                    r.created_at.utcoffset() is not None
                    and parent.created_at.utcoffset() is not None
                    and r.created_at < parent.created_at
                ):
                    add("revision_time_reversal", r.id, parent.id)

    for parent_id, ids in children.items():
        if len(set(ids)) > 1:
            add("branched_revision", parent_id, *ids)

    # Iterative graph walk, linear even for long revision histories.
    seen: set[str] = set()
    for start in by_id:
        path: list[str] = []
        positions: dict[str, int] = {}
        node: str | None = start
        while node is not None and node in by_id and node not in seen:
            if node in positions:
                add("revision_cycle", *path[positions[node]:])
                break
            positions[node] = len(path)
            path.append(node)
            node = by_id[node].supersedes_id
        seen.update(path)

    return tuple(sorted(findings, key=lambda f: (f.code, f.record_ids)))
