from dataclasses import replace
from datetime import datetime, timedelta, timezone
from unittest import TestCase

from apex.memory.integrity import audit_snapshot
from apex.memory.model import MemoryKind, MemoryRecord, VerificationStatus

NOW = datetime(2026, 12, 17, tzinfo=timezone.utc)


def record(**kwargs):
    r = MemoryRecord.new(kind=MemoryKind.SEMANTIC, content="fact", source="fixture", created_by="research")
    return replace(r, created_at=NOW - timedelta(days=1), **kwargs)


class TestIntegrity(TestCase):
    def codes(self, *rows):
        return {f.code for f in audit_snapshot(rows, now=NOW)}

    def test_valid_history(self):
        a = record()
        b = record(supersedes_id=a.id)
        self.assertEqual(self.codes(a, b), set())

    def test_verified_without_evidence(self):
        self.assertIn("verified_without_evidence", self.codes(record(verification_status=VerificationStatus.VERIFIED)))

    def test_verified_with_evidence(self):
        self.assertEqual(self.codes(record(verification_status=VerificationStatus.VERIFIED, evidence_for=("ref",))), set())

    def test_conflicting_evidence(self):
        self.assertIn("contradictory_evidence", self.codes(record(evidence_for=("ref",), evidence_against=("ref",))))

    def test_expiry(self):
        self.assertIn("expired", self.codes(record(expires_at=NOW)))

    def test_naive_expiry(self):
        self.assertIn("naive_expiry", self.codes(record(expires_at=NOW.replace(tzinfo=None))))

    def test_branched_revision(self):
        a = record()
        self.assertIn("branched_revision", self.codes(a, record(supersedes_id=a.id), record(supersedes_id=a.id)))

    def test_missing_predecessor(self):
        self.assertIn("missing_predecessor", self.codes(record(supersedes_id="absent")))

    def test_cycle(self):
        a = record()
        b = record(supersedes_id=a.id)
        self.assertIn("revision_cycle", self.codes(replace(a, supersedes_id=b.id), b))

    def test_scope_mismatch(self):
        a = record(domain="a")
        self.assertIn("revision_scope_mismatch", self.codes(a, record(domain="b", supersedes_id=a.id)))

    def test_duplicate(self):
        a = record()
        self.assertIn("duplicate_id", self.codes(a, a))

    def test_nonfinite_confidence(self):
        self.assertIn("invalid_confidence", self.codes(record(confidence=float("nan"))))

    def test_external_provenance(self):
        self.assertIn("missing_external_source", self.codes(record(external_provenance=True)))

    def test_naive_now_rejected(self):
        with self.assertRaises(ValueError):
            audit_snapshot([], now=NOW.replace(tzinfo=None))

    def test_long_history(self):
        rows = [record()]
        for _ in range(2500):
            rows.append(record(supersedes_id=rows[-1].id))
        self.assertEqual(self.codes(*rows), set())

    def test_ambiguous_predecessor_order_invariant(self):
        a = record(domain="a")
        b = replace(a, domain="b")
        child = record(domain="a", supersedes_id=a.id)
        first = audit_snapshot([a, b, child], now=NOW)
        second = audit_snapshot([b, a, child], now=NOW)
        self.assertEqual(first, second)
        self.assertIn("ambiguous_predecessor", {f.code for f in first})
        self.assertNotIn("revision_scope_mismatch", {f.code for f in first})

    def test_blank_evidence_does_not_count(self):
        r = replace(record(), verification_status=VerificationStatus.VERIFIED, evidence_for=(" ",))
        self.assertIn("verified_without_evidence", self.codes(r))
