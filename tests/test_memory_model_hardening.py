from datetime import datetime, timezone
from unittest import TestCase

from apex.memory.model import MemoryKind, MemoryRecord, MemoryRelation, RelationType


class TestModelHardening(TestCase):
    def make_record(self, **overrides):
        args = dict(kind=MemoryKind.SEMANTIC, content="fact", source="fixture", created_by="research")
        return MemoryRecord.new(**(args | overrides))

    def make_relation(self, **overrides):
        args = dict(source_id="a", target_id="b", relation=RelationType.SUPPORTS,
                    provenance="fixture", created_by="research")
        return MemoryRelation.new(**(args | overrides))

    def test_bad_record_confidence(self):
        for value in (True, False, float("nan"), float("inf"), "0.5", None):
            with self.subTest(value=value), self.assertRaises(ValueError):
                self.make_record(confidence=value)

    def test_bad_relation_confidence(self):
        for value in (True, float("nan"), float("-inf"), "0.5"):
            with self.subTest(value=value), self.assertRaises(ValueError):
                self.make_relation(confidence=value)

    def test_missing_author(self):
        for value in ("", " ", None):
            with self.subTest(value=value), self.assertRaises(ValueError):
                self.make_record(created_by=value)
            with self.assertRaises(ValueError):
                self.make_relation(created_by=value)

    def test_db_field_lengths(self):
        for field, value in (("domain", "a" * 65), ("source", "a" * 513),
                             ("created_by", "a" * 17), ("external_source", "a" * 257),
                             ("supersedes_id", "a" * 37)):
            with self.subTest(field=field), self.assertRaises(ValueError):
                self.make_record(**{field: value})

    def test_external_source_required(self):
        for value in (None, "", " "):
            with self.subTest(value=value), self.assertRaises(ValueError):
                self.make_record(external_provenance=True, external_source=value)

    def test_external_source_valid(self):
        r = self.make_record(external_provenance=True, external_source="model-a")
        self.assertEqual(r.external_source, "model-a")

    def test_external_flag_not_string(self):
        with self.assertRaises(ValueError):
            self.make_record(external_provenance="false")

    def test_evidence_not_text_blob(self):
        for value in ("source", None, ("",), (None,), (123,)):
            with self.subTest(value=value), self.assertRaises(ValueError):
                self.make_record(evidence_for=value)

    def test_evidence_list_copied(self):
        refs = ["ref"]
        r = self.make_record(evidence_for=refs)
        refs.append("other")
        self.assertEqual(r.evidence_for, ("ref",))

    def test_expiry_requires_timezone(self):
        with self.assertRaises(ValueError):
            self.make_record(expires_at=datetime(2030, 1, 1))
        self.assertEqual(self.make_record(expires_at=datetime(2030, 1, 1, tzinfo=timezone.utc)).expires_at,
                         datetime(2030, 1, 1, tzinfo=timezone.utc))

    def test_closed_vocabularies(self):
        for field, value in (("kind", "semantic"), ("verification_status", "verified")):
            with self.subTest(field=field), self.assertRaises(ValueError):
                self.make_record(**{field: value})
        with self.assertRaises(ValueError):
            self.make_relation(relation="supports")

    def test_relation_endpoints_not_blank(self):
        for field in ("source_id", "target_id"):
            with self.subTest(field=field), self.assertRaises(ValueError):
                self.make_relation(**{field: " "})
