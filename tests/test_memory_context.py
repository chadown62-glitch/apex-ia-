import random
import unittest
from dataclasses import replace
from datetime import datetime, timedelta, timezone

from apex.memory.model import MemoryKind, MemoryRecord, MemoryRelation, RelationType, VerificationStatus
from apex.memory_context import _propagate_contradictions, select_context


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

    def test_overlapping_conflicts_leave_only_unrelated_record(self):
        rows = [record()]
        for _ in range(25):
            rows.append(record(supersedes_id=rows[-1].id))
        unrelated = record()
        relations = [
            MemoryRelation.new(source_id=rows[i].id, target_id=rows[i + 1].id,
                               relation=RelationType.CONTRADICTS,
                               provenance="fixture", created_by="core")
            for i in range(0, 24, 2)
        ]
        for order, edges in ((rows, relations), (rows[::-1], relations[::-1])):
            result = select(order + [unrelated], edges)
            self.assertEqual([item.record_id for item in result.items], [unrelated.id])

    def test_linear_conflict_propagation_at_snapshot_limit(self):
        class CountedSuccessors(dict):
            reads = 0

            def get(self, key, default=None):
                self.reads += 1
                return super().get(key, default)

        size = 10000
        successors = CountedSuccessors((str(i), str(i + 1)) for i in range(size - 1))
        conflicts = {str(i) for i in range(0, size, 2)}
        _propagate_contradictions(conflicts, successors)
        self.assertEqual(conflicts, {str(i) for i in range(size)})
        self.assertLessEqual(successors.reads, size)

    def test_conflict_propagation_matches_previous_algorithm(self):
        rng = random.Random(119)
        for _ in range(100):
            # A disjoint union of acyclic revision chains.
            successors = {str(i): str(i + 1) for i in range(99) if rng.random() < .8}
            actual = {str(i) for i in range(100) if rng.random() < .25}
            expected = actual.copy()
            for node in tuple(expected):
                while node in successors:
                    node = successors[node]
                    expected.add(node)
            _propagate_contradictions(actual, successors)
            self.assertEqual(actual, expected)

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
