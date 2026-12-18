import unittest
from dataclasses import replace
from datetime import datetime, timedelta, timezone

from apex.memory.model import MemoryKind, MemoryRecord, MemoryRelation, RelationType, VerificationStatus
from apex.memory_context import select_context


NOW = datetime(2026, 12, 18, tzinfo=timezone.utc)


def record(content="Le capteur possède une résolution de 640 pixels", **overrides):
    args = dict(kind=MemoryKind.SEMANTIC, content=content, source="fixture",
                created_by="core", domain="camera", verification_status=VerificationStatus.VERIFIED,
                evidence_for=("measurement-1",))
    args.update(overrides)
    return MemoryRecord.new(**args)


def select(rows, relations=(), **kwargs):
    args = dict(domain="camera", query="résolution capteur", now=NOW)
    args.update(kwargs)
    return select_context(tuple(rows), tuple(relations), **args)


class TestMemoryContext(unittest.TestCase):
    def test_verified_candidate(self):
        r = record()
        result = select([r])
        self.assertEqual(result.status, "CANDIDATES")
        self.assertEqual(result.items[0].record_id, r.id)

    def test_domain_and_verification(self):
        a = record(domain="other")
        b = record(verification_status=VerificationStatus.UNCERTAIN)
        self.assertEqual(select([a, b]).status, "ABSTAIN")

    def test_evidence_required(self):
        self.assertEqual(select([record(evidence_for=())]).status, "ABSTAIN")

    def test_conflicting_evidence(self):
        self.assertEqual(select([record(evidence_against=("opposite",))]).status, "ABSTAIN")

    def test_latest_revision(self):
        old = record()
        new = record("résolution capteur 1280 pixels", supersedes_id=old.id)
        self.assertEqual(select([old, new]).items[0].record_id, new.id)

    def test_expired_revision_no_fallback(self):
        old = record()
        new = record(supersedes_id=old.id, expires_at=NOW - timedelta(seconds=1))
        self.assertEqual(select([old, new]).status, "ABSTAIN")

    def test_invalid_fork(self):
        old = record()
        new = record(supersedes_id=old.id)
        other = record(supersedes_id=old.id)
        self.assertEqual(select([old, new, other]).status, "AMBIGUOUS_SNAPSHOT")

    def test_cycle(self):
        old = record()
        new = record(supersedes_id=old.id)
        self.assertEqual(select([replace(old, supersedes_id=new.id), new]).status, "AMBIGUOUS_SNAPSHOT")

    def test_missing_ancestor(self):
        r = record(supersedes_id="unknown")
        self.assertEqual(select([r]).status, "AMBIGUOUS_SNAPSHOT")

    def test_relation_contradiction(self):
        a, b = record(), record("capteur résolution 1280")
        rel = MemoryRelation.new(source_id=a.id, target_id=b.id, relation=RelationType.CONTRADICTS,
                                 provenance="fixture", created_by="core")
        self.assertEqual(select([a, b], [rel]).status, "ABSTAIN")

    def test_conflict_not_erased_by_revision(self):
        a, b = record(), record("capteur résolution 1280")
        new = record("capteur résolution 1920", supersedes_id=a.id)
        rel = MemoryRelation.new(source_id=a.id, target_id=b.id, relation=RelationType.CONTRADICTS,
                                 provenance="fixture", created_by="core")
        self.assertEqual(select([a, b, new], [rel]).status, "ABSTAIN")

    def test_budget_includes_provenance(self):
        r = record()
        self.assertEqual(select([r], char_budget=len(r.content)).status, "ABSTAIN")

    def test_mismatch_domain_revision(self):
        old = record()
        new = record(domain="other", supersedes_id=old.id)
        self.assertEqual(select([old, new]).status, "AMBIGUOUS_SNAPSHOT")

    def test_deterministic_order(self):
        a, b = record(), record()
        self.assertEqual(select([a, b]), select([b, a]))

    def test_no_match(self):
        self.assertEqual(select([record()], query="éléphant").status, "ABSTAIN")


if __name__ == "__main__":
    unittest.main()
