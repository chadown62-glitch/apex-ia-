"""Actual service/repository transaction boundaries exercised via a local SQLite adapter.

The adapter substitutes SQLAlchemy persistence only; SQLite executes writes,
rollback and fault-injecting triggers. This does not exercise the real ORM.
"""
from __future__ import annotations

import json
import sqlite3
import sys
import tempfile
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path
from types import ModuleType, SimpleNamespace
from unittest import TestCase
from unittest.mock import patch

from apex.errors import PolicyDenied
from apex.memory.model import MemoryKind, MemoryVisibility, RelationType
from apex.memory.service import MemoryService
from apex.policy.engine import PolicyEngine
from apex.policy.model import Action, Subject


@contextmanager
def session_scope(factory):
    conn = factory()
    try:
        with conn:
            yield conn
    finally:
        conn.close()


class SQLiteMemoryRepository:
    def __init__(self, session):
        self.db = session

    def create_record(self, **fields):
        self.db.execute("INSERT INTO records VALUES (?,?,?,?)", (
            fields["id"], fields["supersedes_id"], fields["visibility"],
            json.dumps(fields, default=str),
        ))

    def get_record(self, record_id):
        row = self.db.execute("SELECT payload,visibility FROM records WHERE id=?", (record_id,)).fetchone()
        if row is None:
            return None
        values = json.loads(row[0])
        values["visibility"] = row[1]
        values["created_at"] = datetime.fromisoformat(values["created_at"])
        if values["expires_at"]:
            values["expires_at"] = datetime.fromisoformat(values["expires_at"])
        return SimpleNamespace(**values)

    def find_successor(self, record_id):
        return self.db.execute("SELECT id FROM records WHERE predecessor=?", (record_id,)).fetchone()

    def promote_to_shared(self, record_id):
        return self.db.execute("UPDATE records SET visibility='shared' WHERE id=? AND visibility='own'",
                               (record_id,)).rowcount == 1

    def create_relation(self, **fields):
        self.db.execute("INSERT INTO relations VALUES (?,?)", (fields["id"], json.dumps(fields, default=str)))


class SQLiteEventRepository:
    def __init__(self, session):
        self.db = session

    def add(self, **fields):
        self.db.execute("INSERT INTO events VALUES (?,?)", (fields["context"]["memory_id"], json.dumps(fields, default=str)))


class SQLiteAuditRepository:
    def __init__(self, session):
        self.db = session

    def record(self, **fields):
        self.db.execute("INSERT INTO audits VALUES (?,?)", (fields["target"], json.dumps(fields, default=str)))


class AdapterIntegrityError(Exception):
    pass


class TestMemoryAtomicSQL(TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = str(Path(tmp.name) / "memory.sqlite")
        with sqlite3.connect(self.path) as conn:
            conn.executescript("""
                CREATE TABLE records(id TEXT PRIMARY KEY, predecessor TEXT UNIQUE,
                                     visibility TEXT NOT NULL, payload TEXT NOT NULL);
                CREATE TABLE relations(id TEXT PRIMARY KEY, payload TEXT NOT NULL);
                CREATE TABLE events(target TEXT NOT NULL, payload TEXT NOT NULL);
                CREATE TABLE audits(target TEXT NOT NULL, payload TEXT NOT NULL);
            """)
        engine = ModuleType("apex.db.engine")
        engine.session_scope = session_scope
        repos = ModuleType("apex.db.repositories")
        repos.MemoryRepository = SQLiteMemoryRepository
        repos.EventRepository = SQLiteEventRepository
        repos.AuditLogRepository = SQLiteAuditRepository
        exc = ModuleType("sqlalchemy.exc")
        exc.IntegrityError = AdapterIntegrityError
        modules = {"apex.db.engine": engine, "apex.db.repositories": repos, "sqlalchemy.exc": exc}
        patcher = patch.dict(sys.modules, modules)
        patcher.start()
        self.addCleanup(patcher.stop)
        self.factory = lambda: sqlite3.connect(self.path)
        self.service = MemoryService(self.factory)

    def counts(self):
        with sqlite3.connect(self.path) as db:
            return tuple(db.execute("SELECT COUNT(*) FROM " + table).fetchone()[0]
                         for table in ("records", "relations", "events", "audits"))

    def fail(self, table):
        if table not in ("events", "audits"):
            raise ValueError("invalid test table")
        with sqlite3.connect(self.path) as db:
            db.execute(f"CREATE TRIGGER reject_{table} BEFORE INSERT ON {table} "
                       "BEGIN SELECT RAISE(ABORT, 'injected test failure'); END")

    def write(self, content="fact"):
        return self.service.write(kind=MemoryKind.SEMANTIC, content=content, source="fixture",
                                  created_by=Subject.RESEARCH)

    def test_write_success_and_matching_journal(self):
        record = self.write()
        self.assertEqual(self.counts(), (1, 0, 1, 1))
        with sqlite3.connect(self.path) as db:
            e = json.loads(db.execute("SELECT payload FROM events").fetchone()[0])
            a = json.loads(db.execute("SELECT payload FROM audits").fetchone()[0])
        self.assertEqual(e["context"]["memory_id"], record.id)
        self.assertEqual(a["target"], record.id)
        self.assertEqual(a["actor"], Subject.RESEARCH.value)
        self.assertEqual(e["ts"], a["ts"])

    def test_write_event_failure_rolls_back(self):
        self.fail("events")
        with self.assertRaises(sqlite3.IntegrityError):
            self.write()
        self.assertEqual(self.counts(), (0, 0, 0, 0))

    def test_write_audit_failure_rolls_back_event_and_record(self):
        self.fail("audits")
        with self.assertRaises(sqlite3.IntegrityError):
            self.write()
        self.assertEqual(self.counts(), (0, 0, 0, 0))

    def test_revision_audit_failure_preserves_root_and_allows_retry(self):
        root = self.write()
        self.fail("audits")
        with self.assertRaises(sqlite3.IntegrityError):
            self.service.revise(root.id, requested_by=Subject.RESEARCH, content="new", source="fixture")
        self.assertEqual(self.counts(), (1, 0, 1, 1))
        with sqlite3.connect(self.path) as db:
            db.execute("DROP TRIGGER reject_audits")
        updated = self.service.revise(root.id, requested_by=Subject.RESEARCH, content="new", source="fixture")
        self.assertEqual(updated.supersedes_id, root.id)
        self.assertEqual(self.counts(), (2, 0, 2, 2))

    def test_relation_audit_failure_rolls_back(self):
        a, b = self.write("a"), self.write("b")
        self.fail("audits")
        with self.assertRaises(sqlite3.IntegrityError):
            self.service.relate(source_id=a.id, target_id=b.id, relation=RelationType.SUPPORTS,
                                provenance="fixture", requested_by=Subject.RESEARCH)
        self.assertEqual(self.counts(), (2, 0, 2, 2))

    def test_successful_relation_journal(self):
        a, b = self.write("a"), self.write("b")
        relation = self.service.relate(source_id=a.id, target_id=b.id, relation=RelationType.SUPPORTS,
                                       provenance="fixture", requested_by=Subject.RESEARCH)
        self.assertEqual(self.counts(), (2, 1, 3, 3))
        with sqlite3.connect(self.path) as db:
            self.assertEqual(db.execute("SELECT COUNT(*) FROM audits WHERE target=?", (relation.id,)).fetchone(),
                             (1,))

    def test_promotion_audit_failure_preserves_visibility(self):
        root = self.write()
        self.service = MemoryService(self.factory, policy=PolicyEngine(allowlist={
            Subject.HUMAN: frozenset({Action.PROMOTE_MEMORY_TO_SHARED}),
            Subject.CORE: frozenset({Action.WRITE_AUDIT_LOG}),
        }))
        self.fail("audits")
        with self.assertRaises(sqlite3.IntegrityError):
            self.service.promote_to_shared(root.id, requested_by=Subject.HUMAN)
        self.assertIs(self.service.get(root.id).visibility, MemoryVisibility.OWN)
        self.assertEqual(self.counts(), (1, 0, 1, 1))

    def test_promotion_success_and_duplicate_not_journaled(self):
        root = self.write()
        self.service = MemoryService(self.factory, policy=PolicyEngine(allowlist={
            Subject.HUMAN: frozenset({Action.PROMOTE_MEMORY_TO_SHARED}),
            Subject.CORE: frozenset({Action.WRITE_AUDIT_LOG}),
        }))
        self.assertIs(self.service.promote_to_shared(root.id, requested_by=Subject.HUMAN).visibility,
                      MemoryVisibility.SHARED)
        self.assertEqual(self.counts(), (1, 0, 2, 2))
        with self.assertRaises(ValueError):
            self.service.promote_to_shared(root.id, requested_by=Subject.HUMAN)
        self.assertEqual(self.counts(), (1, 0, 2, 2))

    def test_audit_permission_denied_before_mutation(self):
        self.service = MemoryService(self.factory, policy=PolicyEngine(allowlist={
            Subject.RESEARCH: frozenset({Action.WRITE_OWN_MEMORY}),
        }))
        with self.assertRaises(PolicyDenied):
            self.write()
        self.assertEqual(self.counts(), (0, 0, 0, 0))
