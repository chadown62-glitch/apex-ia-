"""Enforce at most one successor per predecessor in memory revision histories.

Revision ID: 8e2c6af921de
Revises: 749e6b764126

Existing forks cause migration failure, never automatic deletion or selection.
Multiple independent roots remain possible (NULL supersedes_id).
"""

from __future__ import annotations

from collections.abc import Sequence

from alembic import op

revision: str = "8e2c6af921de"
down_revision: str | None = "749e6b764126"
branch_labels: Sequence[str] | None = None
depends_on: Sequence[str] | None = None


def upgrade() -> None:
    op.execute(
        "CREATE UNIQUE INDEX uq_memory_records_single_successor "
        "ON memory_records (supersedes_id)"
    )


def downgrade() -> None:
    op.execute("DROP INDEX uq_memory_records_single_successor")
