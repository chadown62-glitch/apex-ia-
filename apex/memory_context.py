"""Conservative read-only context selection over an already authorized snapshot.

This is not a new MemoryService, permission engine, embedding model or truth
oracle. The host must authorize the complete records and relations first.
Only a domain is selected here; a domain is not a user/project ACL.
"""
from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass
from datetime import datetime

from apex.memory.model import MemoryKind, MemoryRecord, MemoryRelation, RelationType, VerificationStatus


@dataclass(frozen=True)
class ContextItem:
    record_id: str
    content: str
    source: str
    evidence: tuple[str, ...]


@dataclass(frozen=True)
class ContextSelection:
    status: str
    items: tuple[ContextItem, ...]
    used_chars: int


# Fixed French/English function words (casefolded, NFC). They carry no topic,
# so sharing only these with a query must not make a record relevant. Single
# letters cover elisions split by the tokenizer ("l'image" -> "l", "image").
# Changing this list changes LEXICAL_PROTOCOL.
STOPWORDS = frozenset({
    "a", "à", "ai", "au", "aux", "avec", "c", "ça", "car", "ce", "ces", "cet", "cette",
    "d", "dans", "de", "des", "donc", "dont", "du", "elle", "elles", "en", "est", "et",
    "été", "être", "il", "ils", "j", "je", "l", "la", "le", "les", "leur", "leurs",
    "lui", "m", "ma", "mais", "me", "mes", "mon", "n", "ne", "ni", "nos", "notre",
    "nous", "on", "ont", "ou", "où", "par", "pas", "pour", "qu", "quand", "que", "quel",
    "quelle", "quelles", "quels", "qui", "quoi", "s", "sa", "sans", "se", "ses", "son",
    "sont", "sur", "t", "ta", "te", "tes", "ton", "tu", "un", "une", "vos", "votre",
    "vous", "y", "an", "and", "are", "as", "at", "be", "been", "being", "but", "by",
    "did", "do", "does", "for", "from", "had", "has", "have", "he", "her", "his", "how",
    "i", "if", "in", "into", "is", "it", "its", "my", "no", "not", "of",
    "or", "our", "she", "so", "than", "that", "the", "their", "them", "then", "these",
    "they", "this", "those", "to", "was", "we", "were", "what", "when", "where",
    "which", "who", "whom", "whose", "why", "will", "with", "you", "your",
})

LEXICAL_PROTOCOL = "stopword-filtered-v1"


def _tokens(text: str) -> frozenset[str]:
    """Content terms: casefolded NFC word tokens minus fixed function words."""
    words = re.findall(r"[^\W_]+", unicodedata.normalize("NFC", text).casefold())
    return frozenset(words) - STOPWORDS


def _aware(when: datetime) -> bool:
    return isinstance(when, datetime) and when.utcoffset() is not None


def _propagate_contradictions(contradicted: set[str], successors: dict[str, str]) -> None:
    """Extend conflicts through an already validated revision graph in linear time."""
    propagated: set[str] = set()
    for start in tuple(contradicted):
        node = start
        while node not in propagated:
            propagated.add(node)
            contradicted.add(node)
            successor = successors.get(node)
            if successor is None:
                break
            node = successor


def _validate_request(domain: str, query: str, now: datetime,
                      char_budget: int, max_items: int) -> None:
    if not isinstance(domain, str) or not domain.strip():
        raise ValueError("explicit domain required")
    if not _aware(now):
        raise ValueError("explicit timezone-aware time required")
    if not isinstance(query, str) or not query.strip() or len(query) > 16000:
        raise ValueError("invalid query")
    if type(char_budget) is not int or not 1 <= char_budget <= 100000:
        raise ValueError("invalid character budget")
    if type(max_items) is not int or not 1 <= max_items <= 100:
        raise ValueError("invalid item budget")


def _eligible_context(records: tuple[MemoryRecord, ...],
                      relations: tuple[MemoryRelation, ...], *,
                      domain: str, now: datetime) -> tuple[ContextItem, ...] | None:
    """Shared eligibility gate. None means an ambiguous snapshot."""
    if not isinstance(records, tuple) or not isinstance(relations, tuple):
        raise ValueError("immutable snapshot containers required")
    if len(records) > 10000 or len(relations) > 20000:
        raise ValueError("snapshot exceeds diagnostic bound")
    by_id: dict[str, MemoryRecord] = {}
    successors: dict[str, str] = {}
    for record in records:
        if not isinstance(record, MemoryRecord) or not isinstance(record.id, str) or not record.id.strip():
            return None
        if record.id in by_id:
            return None
        by_id[record.id] = record
    for record in records:
        predecessor = record.supersedes_id
        if predecessor is None:
            continue
        if (
            predecessor not in by_id or predecessor in successors
            or by_id[predecessor].domain != record.domain
            or by_id[predecessor].kind != record.kind
        ):
            return None
        successors[predecessor] = record.id
    # Linear walk from each root; all records must be visited, including cycles.
    visited = set()
    for record in records:
        if record.supersedes_id is not None:
            continue
        node = record.id
        while node is not None:
            if node in visited:
                return None
            visited.add(node)
            node = successors.get(node)
    if len(visited) != len(records):
        return None
    contradicted: set[str] = set()
    relation_ids: set[str] = set()
    for relation in relations:
        if not isinstance(relation, MemoryRelation) or relation.id in relation_ids:
            return None
        relation_ids.add(relation.id)
        if relation.source_id not in by_id or relation.target_id not in by_id:
            return None
        if relation.relation == RelationType.CONTRADICTS:
            contradicted.update((relation.source_id, relation.target_id))
    # A revision alone does not demonstrate resolution of a recorded conflict.
    _propagate_contradictions(contradicted, successors)

    candidates = []
    for record in records:
        if record.domain != domain or record.kind != MemoryKind.SEMANTIC or record.id in successors:
            continue
        if record.id in contradicted or record.verification_status != VerificationStatus.VERIFIED:
            continue
        if record.expires_at is not None and (not _aware(record.expires_at) or record.expires_at <= now):
            continue
        if (
            not isinstance(record.source, str) or not record.source.strip()
            or not isinstance(record.content, str) or not record.content.strip()
            or not record.evidence_for or any(not isinstance(e, str) or not e.strip() for e in record.evidence_for)
            or record.evidence_against
            or (record.external_provenance and (
                not isinstance(record.external_source, str) or not record.external_source.strip()))
        ):
            continue
        candidates.append(ContextItem(
            record.id, record.content, record.source, tuple(record.evidence_for)))
    return tuple(candidates)


def _pack_context(ordered: tuple[ContextItem, ...], char_budget: int,
                  max_items: int) -> ContextSelection:
    items = []
    used = 0
    for item in ordered:
        # Budget counts all serialized text fields, not just content.
        cost = sum(map(len, (item.record_id, item.content, item.source, *item.evidence)))
        if used + cost > char_budget:
            continue
        items.append(item)
        used += cost
        if len(items) >= max_items:
            break
    return ContextSelection("CANDIDATES" if items else "ABSTAIN", tuple(items), used)



def select_context(
    records: tuple[MemoryRecord, ...],
    relations: tuple[MemoryRelation, ...],
    *,
    domain: str,
    query: str,
    now: datetime,
    char_budget: int = 4096,
    max_items: int = 5,
) -> ContextSelection:
    """Select whole evidenced, current records using lexical relevance.

    Fail closed on ambiguous revision graph or incomplete relation references.
    No fallback to a superseded record if its successor is expired/unverified.
    A result is a context candidate, never proof that the answer is correct.
    """
    _validate_request(domain, query, now, char_budget, max_items)
    eligible = _eligible_context(records, relations, domain=domain, now=now)
    if eligible is None:
        return ContextSelection("AMBIGUOUS_SNAPSHOT", (), 0)
    query_terms = _tokens(query)
    candidates = []
    for item in eligible:
        overlap = len(query_terms & _tokens(item.content))
        if overlap:
            candidates.append((-overlap, item.record_id, item))
    return _pack_context(tuple(item for _, _, item in sorted(candidates)), char_budget, max_items)
