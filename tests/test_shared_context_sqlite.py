"""Actual in-memory SQLite persistence for the conservative shared-context path."""
import importlib.util
import unittest
from dataclasses import replace
from datetime import datetime, timedelta, timezone

from apex.memory.model import MemoryKind, MemoryRecord, MemoryRelation, MemoryVisibility, RelationType, VerificationStatus
from apex.memory.service import MemoryService
from apex.policy.model import Subject
from tests.test_shared_context_service import embedding_batch


@unittest.skipUnless(importlib.util.find_spec("sqlalchemy"), "SQLite ORM test requires SQLAlchemy")
class SharedContextSQLiteTests(unittest.TestCase):
    def setUp(self):
        from sqlalchemy import create_engine
        from apex.db.engine import build_session_factory
        from apex.db.models import Base

        self.engine = create_engine("sqlite:///:memory:", future=True)
        Base.metadata.create_all(self.engine)
        self.service = MemoryService(build_session_factory(self.engine))
        self.repo = self.service._repo

    def tearDown(self):
        self.engine.dispose()

    def insert(self, *, shared=True, **overrides):
        args = dict(kind=MemoryKind.SEMANTIC, content="sensor resolution 640 pixels", source="fixture",
                    created_by=Subject.HUMAN.value, domain="camera",
                    verification_status=VerificationStatus.VERIFIED, evidence_for=("measurement",))
        args.update(overrides)
        record = MemoryRecord.new(**args)
        if shared:
            record = replace(record, visibility=MemoryVisibility.SHARED)
        self.repo.create_record(record)
        return record

    def select(self, **params):
        args = dict(requested_by=Subject.HUMAN, domain="camera", query="sensor")
        args.update(params)
        return self.service.select_shared_context(**args)

    def test_only_shared_verified_semantic_domain(self):
        wanted = self.insert()
        self.insert(shared=False, content="sensor private text")
        self.insert(domain="other", content="sensor other domain")
        self.insert(verification_status=VerificationStatus.UNCERTAIN)
        self.insert(kind=MemoryKind.PROCEDURAL)
        self.insert(evidence_for=())
        self.insert(expires_at=datetime.now(timezone.utc) - timedelta(days=1))
        result = self.select()
        self.assertEqual(result.status, "CANDIDATES")
        self.assertEqual([x.record_id for x in result.items], [wanted.id])
        self.assertNotIn("private text", str(result))

    def test_unshared_successor_blocks_old_shared_root(self):
        root = self.insert()
        self.insert(shared=False, supersedes_id=root.id, content="sensor private revision")
        self.assertEqual(self.select().status, "ABSTAIN")

    def test_shared_revision_chain_is_deferred(self):
        root = self.insert()
        self.insert(supersedes_id=root.id)
        self.assertEqual(self.select().status, "ABSTAIN")

    def test_incoming_and_outgoing_relations_excluded(self):
        outgoing, incoming, private = self.insert(), self.insert(), self.insert(shared=False)
        for source, target in ((outgoing, private), (private, incoming)):
            self.repo.create_relation(MemoryRelation.new(
                source_id=source.id, target_id=target.id, relation=RelationType.CONTRADICTS,
                provenance="private fixture", created_by=Subject.HUMAN.value))
        self.assertEqual(self.select().status, "ABSTAIN")

    def test_selection_not_truncated(self):
        self.insert()
        self.insert()
        self.assertEqual(self.select(max_records=1).status, "AMBIGUOUS_SNAPSHOT")

    def test_vector_retrieval_excludes_private_wrong_domain_and_hidden_edges(self):
        wanted = self.insert()
        self.insert(shared=False, content="private fixture")
        self.insert(domain="other", content="other domain fixture")
        old = self.insert()
        self.insert(shared=False, supersedes_id=old.id)
        related, private = self.insert(), self.insert(shared=False)
        self.repo.create_relation(MemoryRelation.new(
            source_id=private.id, target_id=related.id,
            relation=RelationType.CONTRADICTS, provenance="private fixture",
            created_by=Subject.HUMAN.value))
        self.insert(verification_status=VerificationStatus.UNCERTAIN)
        query = "frame dimensions"
        def select_vector(records):
            return self.service.select_shared_vector_context(
                requested_by=Subject.HUMAN, domain="camera", query=query,
                embeddings=embedding_batch(query, records), vector_weight=.6)
        self.assertEqual([x.record_id for x in select_vector((wanted,)).items], [wanted.id])
        for excluded in (old, related, private):
            with self.subTest(record_id=excluded.id), self.assertRaises(ValueError):
                select_vector((wanted, excluded))
