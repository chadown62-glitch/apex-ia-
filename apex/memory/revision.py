"""Classify revision conflicts without depending on optional DB packages."""
from __future__ import annotations

import sqlite3

REVISION_INDEX = "uq_memory_records_single_successor"


class MemoryRevisionConflict(ValueError):
    """The predecessor already has a successor; no competing revision was saved."""


def is_revision_conflict(error: BaseException) -> bool:
    """Recognize only this uniqueness violation, not arbitrary integrity errors."""
    if isinstance(error, sqlite3.IntegrityError):
        return (
            getattr(error, "sqlite_errorcode", None) == sqlite3.SQLITE_CONSTRAINT_UNIQUE
            and str(error) == "UNIQUE constraint failed: memory_records.supersedes_id"
        )
    # psycopg exposes SQLSTATE and diagnostic constraint name.
    return (
        getattr(error, "sqlstate", None) == "23505"
        and getattr(getattr(error, "diag", None), "constraint_name", None) == REVISION_INDEX
    )
