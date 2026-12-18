"""Read-only shared-memory selection through the existing policy; storage double."""
from dataclasses import replace
from unittest import TestCase
from unittest.mock import Mock

from apex.errors import PolicyDenied
from apex.memory.model import MemoryKind, MemoryRecord, MemoryVisibility, VerificationStatus
from apex.memory.service import MemoryService
from apex.memory_vector_context import EmbeddingBatch, RecordVector, text_digest
from apex.policy.engine import PolicyEngine
from apex.policy.model import Subject


def row(**overrides):
    args = dict(kind=MemoryKind.SEMANTIC, content="sensor resolution 640 pixels", source="fixture",
                created_by=Subject.HUMAN.value, domain="camera",
                verification_status=VerificationStatus.VERIFIED, evidence_for=("measurement",))
    args.update(overrides)
    return replace(MemoryRecord.new(**args), visibility=MemoryVisibility.SHARED)


def embedding_batch(query, records):
    return EmbeddingBatch("fixture-model", "a" * 64, text_digest(query), (1., 0.),
                          tuple(RecordVector(r.id, text_digest(r.content), (1., 0.))
                                for r in records))


class SharedContextServiceTests(TestCase):
    def setUp(self):
        self.service = MemoryService(None)
        self.service._repo = Mock()

    def select(self, **overrides):
        args = dict(requested_by=Subject.HUMAN, domain="camera", query="sensor resolution")
        args.update(overrides)
        return self.service.select_shared_context(**args)

    def test_selects_verified_record(self):
        value = row()
        self.service._repo.list_shared_context_roots.return_value = (value,)
        result = self.select()
        self.assertEqual(result.status, "CANDIDATES")
        self.assertEqual(result.items[0].record_id, value.id)
        self.service._repo.list_shared_context_roots.assert_called_once_with(domain="camera", limit=1001)

    def test_denial_precedes_storage(self):
        self.service.policy = PolicyEngine(allowlist={})
        with self.assertRaises(PolicyDenied):
            self.select()
        self.service._repo.list_shared_context_roots.assert_not_called()

    def test_partial_snapshot_refused(self):
        self.service._repo.list_shared_context_roots.return_value = (row(), row())
        result = self.select(max_records=1)
        self.assertEqual(result.status, "AMBIGUOUS_SNAPSHOT")
        self.assertFalse(result.items)

    def test_private_or_wrong_domain_row_fails_closed(self):
        sample = row()
        for bad in (replace(sample, visibility=MemoryVisibility.OWN), replace(sample, domain="other"),
                    replace(sample, supersedes_id="hidden"), replace(sample, kind=MemoryKind.EPISODIC)):
            with self.subTest(bad=bad.kind):
                self.service._repo.list_shared_context_roots.return_value = (bad,)
                self.assertEqual(self.select().status, "AMBIGUOUS_SNAPSHOT")

    def test_invalid_budget_before_storage(self):
        for params in ({"max_records": True}, {"query": ""}, {"char_budget": 0}):
            with self.subTest(params=params), self.assertRaises(ValueError):
                self.select(**params)
        self.service._repo.list_shared_context_roots.assert_not_called()


class SharedVectorContextServiceTests(TestCase):
    def setUp(self):
        self.service = MemoryService(None)
        self.service._repo = Mock()
        self.wanted = row(content="sensor resolution 640 pixels")
        self.service._repo.list_shared_context_roots.return_value = (self.wanted,)

    def select(self, **overrides):
        query = "frame dimensions"
        args = dict(requested_by=Subject.HUMAN, domain="camera", query=query,
                    embeddings=embedding_batch(query, (self.wanted,)))
        args.update(overrides)
        return self.service.select_shared_vector_context(**args)

    def test_explicit_vector_retrieves_nonlexical_match_read_only(self):
        from unittest.mock import call
        self.assertEqual(self.service.select_shared_context(
            requested_by=Subject.HUMAN, domain="camera", query="frame dimensions"
        ).status, "ABSTAIN")
        self.service._repo.reset_mock()
        for weight in (1., .6):
            with self.subTest(weight=weight):
                result = self.select(vector_weight=weight)
                self.assertEqual(result.status, "CANDIDATES")
                self.assertEqual([x.record_id for x in result.items], [self.wanted.id])
        self.assertEqual(self.service._repo.mock_calls,
                         [call.list_shared_context_roots(domain="camera", limit=1001)] * 2)

    def test_authorization_precedes_even_invalid_input(self):
        self.service.policy = PolicyEngine(allowlist={})
        with self.assertRaises(PolicyDenied):
            self.select(query="", embeddings=None)
        self.assertEqual(self.service._repo.mock_calls, [])

    def test_invalid_common_parameters_before_read(self):
        for params in ({"max_records": 0}, {"max_items": True}, {"domain": ""},
                       {"query": ""}, {"char_budget": 0}):
            with self.subTest(params=params), self.assertRaises(ValueError):
                self.select(**params)
        self.assertEqual(self.service._repo.mock_calls, [])

    def test_over_limit_no_partial_vector_result(self):
        self.service._repo.list_shared_context_roots.return_value = (self.wanted, row())
        result = self.select(max_records=1)
        self.assertEqual(result.status, "AMBIGUOUS_SNAPSHOT")
        self.assertEqual(result.items, ())
        self.service._repo.list_shared_context_roots.assert_called_once_with(domain="camera", limit=2)

    def test_invalid_repository_snapshot_refused_both_modes(self):
        for bad in ((replace(self.wanted, visibility=MemoryVisibility.OWN),),
                    (replace(self.wanted, domain="other"),),
                    (replace(self.wanted, supersedes_id="hidden"),),
                    (replace(self.wanted, kind=MemoryKind.EPISODIC),),
                    (None,), [self.wanted], (self.wanted, self.wanted)):
            with self.subTest(type=type(bad)):
                self.service._repo.list_shared_context_roots.return_value = bad
                self.assertEqual(self.select().status, "AMBIGUOUS_SNAPSHOT")
                self.assertEqual(self.service.select_shared_context(
                    requested_by=Subject.HUMAN, domain="camera", query="sensor"
                ).status, "AMBIGUOUS_SNAPSHOT")

    def test_stale_query_or_content_and_unknown_vector_refused(self):
        query = "frame dimensions"
        current = embedding_batch(query, (self.wanted,))
        for malformed in (embedding_batch("different query", (self.wanted,)),
                          embedding_batch(query, (replace(self.wanted, content="stale"),)),
                          embedding_batch(query, (row(),)),
                          replace(current, records=())):
            with self.subTest(batch=malformed), self.assertRaises(ValueError):
                self.select(embeddings=malformed)

    def test_ineligible_embedding_not_accepted(self):
        uncertain = row(verification_status=VerificationStatus.UNCERTAIN)
        self.service._repo.list_shared_context_roots.return_value = (self.wanted, uncertain)
        self.assertEqual(self.select().status, "CANDIDATES")
        with self.assertRaises(ValueError):
            self.select(embeddings=embedding_batch("frame dimensions", (self.wanted, uncertain)))

    def test_budget_and_threshold_respected(self):
        self.assertEqual(self.select(char_budget=1).status, "ABSTAIN")
        for params in ({"min_similarity": 0.}, {"vector_weight": float("nan")}):
            with self.subTest(params=params), self.assertRaises(ValueError):
                self.select(**params)

    def test_no_lexical_fallback_when_vector_incomplete(self):
        with self.assertRaises(ValueError):
            self.select(query="sensor", embeddings=embedding_batch("sensor", ()), vector_weight=.6)

    def test_empty_eligible_snapshot_with_empty_batch_abstains(self):
        self.service._repo.list_shared_context_roots.return_value = ()
        self.assertEqual(self.select(
            embeddings=embedding_batch("frame dimensions", ())
        ).status, "ABSTAIN")

    def test_prepare_complete_and_rank_rechecks_current_content(self):
        query = "frame dimensions"
        plan = self.service.prepare_shared_embedding_inputs(
            requested_by=Subject.HUMAN, domain="camera", query=query)
        self.assertEqual(plan.status, "READY")
        vectors = EmbeddingBatch("fixture-model", "a" * 64, plan.query_sha256, (1., 0.),
                                 tuple(RecordVector(x.record_id, x.content_sha256, (1., 0.))
                                       for x in plan.records))
        self.assertEqual(self.select(embeddings=vectors).status, "CANDIDATES")
        self.service._repo.list_shared_context_roots.return_value = (
            replace(self.wanted, content="changed content"),)
        with self.assertRaises(ValueError):
            self.select(embeddings=vectors)

    def test_prepare_denial_precedes_storage(self):
        self.service.policy = PolicyEngine(allowlist={})
        with self.assertRaises(PolicyDenied):
            self.service.prepare_shared_embedding_inputs(
                requested_by=Subject.HUMAN, domain="camera", query="sensor")
        self.assertEqual(self.service._repo.mock_calls, [])

    def test_prepare_wrong_visibility_and_overflow_have_no_records(self):
        for rows, limit in (((replace(self.wanted, visibility=MemoryVisibility.OWN),), 10),
                            ((self.wanted, row()), 1)):
            self.service._repo.list_shared_context_roots.return_value = rows
            result = self.service.prepare_shared_embedding_inputs(
                requested_by=Subject.HUMAN, domain="camera", query="sensor", max_records=limit)
            self.assertEqual(result.status, "AMBIGUOUS_SNAPSHOT")
            self.assertEqual(result.records, ())

    def test_prepare_read_only_and_budget_all_or_none(self):
        from unittest.mock import call
        result = self.service.prepare_shared_embedding_inputs(
            requested_by=Subject.HUMAN, domain="camera", query="sensor", char_budget=1)
        self.assertEqual(result.status, "BUDGET_EXCEEDED")
        self.assertEqual(result.records, ())
        self.assertEqual(self.service._repo.mock_calls,
                         [call.list_shared_context_roots(domain="camera", limit=1001)])
