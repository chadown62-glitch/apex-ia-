"""Exercise the actual migration SQL on local SQLite, not PostgreSQL/Alembic."""
from __future__ import annotations

import importlib.util
import sqlite3
import sys
import tempfile
import threading
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import patch

from apex.memory.revision import is_revision_conflict

MIGRATION = Path(__file__).resolve().parents[1] / "migrations/versions/8e2c6af921de_memory_single_successor.py"


def run_migration(db, direction):
    # Execute exact SQL from the migration with a minimal Alembic adapter.
    # This exercises SQL semantics only, not Alembic transaction management.
    spec = importlib.util.spec_from_file_location("revision_migration", MIGRATION)
    module = importlib.util.module_from_spec(spec)
    with patch.dict(sys.modules, {"alembic": SimpleNamespace(op=SimpleNamespace(execute=db.execute))}):
        spec.loader.exec_module(module)
        getattr(module, direction)()


class TestRevisionSQL(TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path = str(Path(self.tmp.name) / "memory.sqlite")
        with sqlite3.connect(self.path) as db:
            db.execute("CREATE TABLE memory_records (id TEXT PRIMARY KEY, supersedes_id TEXT, content TEXT)")
            db.execute("INSERT INTO memory_records VALUES ('root', NULL, 'original')")

    def test_multiple_roots_allowed(self):
        with sqlite3.connect(self.path) as db:
            run_migration(db, "upgrade")
            db.execute("INSERT INTO memory_records VALUES ('other', NULL, 'other')")
            self.assertEqual(db.execute("SELECT COUNT(*) FROM memory_records").fetchone()[0], 2)

    def test_two_successors_rejected_and_original_preserved(self):
        with sqlite3.connect(self.path) as db:
            run_migration(db, "upgrade")
            db.execute("INSERT INTO memory_records VALUES ('a', 'root', 'first')")
            with self.assertRaises(sqlite3.IntegrityError) as caught:
                db.execute("INSERT INTO memory_records VALUES ('b', 'root', 'second')")
            self.assertTrue(is_revision_conflict(caught.exception))
            self.assertEqual(db.execute("SELECT content FROM memory_records WHERE id='root'").fetchone(),
                             ("original",))
            db.execute("INSERT INTO memory_records VALUES ('c', 'a', 'next')")
            self.assertEqual(db.execute("SELECT COUNT(*) FROM memory_records").fetchone()[0], 3)

    def test_existing_fork_blocks_migration_without_deleting_data(self):
        with sqlite3.connect(self.path) as db:
            db.executemany("INSERT INTO memory_records VALUES (?, 'root', 'revision')", [("a",), ("b",)])
            db.commit()
            with self.assertRaises(sqlite3.IntegrityError):
                run_migration(db, "upgrade")
            self.assertEqual(db.execute("SELECT COUNT(*) FROM memory_records").fetchone()[0], 3)

    def test_downgrade_and_reupgrade(self):
        with sqlite3.connect(self.path) as db:
            run_migration(db, "upgrade")
            run_migration(db, "downgrade")
            self.assertFalse(any(row[1] == "uq_memory_records_single_successor"
                                 for row in db.execute("PRAGMA index_list(memory_records)")))
            run_migration(db, "upgrade")
            self.assertTrue(any(row[1] == "uq_memory_records_single_successor"
                                for row in db.execute("PRAGMA index_list(memory_records)")))

    def test_concurrent_writers_and_reopen(self):
        with sqlite3.connect(self.path) as db:
            run_migration(db, "upgrade")
        gate = threading.Barrier(8)

        def writer(i):
            try:
                with sqlite3.connect(self.path, timeout=10) as db:
                    gate.wait(timeout=10)
                    db.execute("INSERT INTO memory_records VALUES (?, 'root', ?)", (f"r{i}", str(i)))
                return "committed"
            except sqlite3.IntegrityError as exc:
                if not is_revision_conflict(exc):
                    raise
                return "conflict"

        with ThreadPoolExecutor(max_workers=8) as pool:
            outcomes = list(pool.map(writer, range(8)))
        self.assertEqual(outcomes.count("committed"), 1)
        self.assertEqual(outcomes.count("conflict"), 7)
        with sqlite3.connect(self.path) as reopened:
            self.assertEqual(reopened.execute("SELECT COUNT(*) FROM memory_records WHERE supersedes_id='root'").fetchone(),
                             (1,))
            self.assertEqual(reopened.execute("SELECT content FROM memory_records WHERE id='root'").fetchone(),
                             ("original",))

    def test_rollback_allows_later_revision(self):
        with sqlite3.connect(self.path) as db:
            run_migration(db, "upgrade")
            db.execute("INSERT INTO memory_records VALUES ('a', 'root', 'first')")
            db.rollback()
            db.execute("INSERT INTO memory_records VALUES ('b', 'root', 'second')")
            self.assertEqual(db.execute("SELECT id FROM memory_records WHERE supersedes_id='root'").fetchone(),
                             ("b",))

    def test_primary_key_conflict_not_misclassified(self):
        with sqlite3.connect(self.path) as db:
            run_migration(db, "upgrade")
            with self.assertRaises(sqlite3.IntegrityError) as caught:
                db.execute("INSERT INTO memory_records VALUES ('root', NULL, 'other')")
            self.assertFalse(is_revision_conflict(caught.exception))

    def test_postgres_diagnostic_classifier(self):
        class FakePgError(Exception):
            sqlstate = "23505"
            diag = SimpleNamespace(constraint_name="uq_memory_records_single_successor")

        self.assertTrue(is_revision_conflict(FakePgError()))
        error = FakePgError()
        error.diag = SimpleNamespace(constraint_name="other_unique")
        self.assertFalse(is_revision_conflict(error))
        error.sqlstate = "23503"
        error.diag = SimpleNamespace(constraint_name="uq_memory_records_single_successor")
        self.assertFalse(is_revision_conflict(error))
