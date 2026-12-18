"""Read-only shared-memory selection through the existing policy; storage double."""
from dataclasses import replace
from unittest import TestCase
from unittest.mock import Mock

from apex.errors import PolicyDenied
from apex.memory.model import MemoryKind, MemoryRecord, MemoryVisibility, VerificationStatus
from apex.memory.service import MemoryService
from apex.policy.engine import PolicyEngine
from apex.policy.model import Subject


def row(**overrides):
    args = dict(kind=MemoryKind.SEMANTIC, content="sensor resolution 640 pixels", source="fixture",
                created_by=Subject.HUMAN.value, domain="camera",
                verification_status=VerificationStatus.VERIFIED, evidence_for=("measurement",))
    args.update(overrides)
    return replace(MemoryRecord.new(**args), visibility=MemoryVisibility.SHARED)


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
