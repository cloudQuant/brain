"""repair session summary schema for already-deployed v2 databases

Revision ID: 202607160002
Revises: 202607160001
Create Date: 2026-07-16
"""

from __future__ import annotations

import sqlalchemy as sa

from alembic import op

revision = "202607160002"
down_revision = "202607160001"
branch_labels = None
depends_on = None


def upgrade() -> None:
    inspector = sa.inspect(op.get_bind())
    if "session_summaries" not in inspector.get_table_names():
        return

    columns = {
        column["name"] for column in inspector.get_columns("session_summaries")
    }
    if "deleted_at" not in columns:
        op.add_column(
            "session_summaries",
            sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        )


def downgrade() -> None:
    inspector = sa.inspect(op.get_bind())
    if "session_summaries" not in inspector.get_table_names():
        return

    columns = {
        column["name"] for column in inspector.get_columns("session_summaries")
    }
    if "deleted_at" in columns:
        op.drop_column("session_summaries", "deleted_at")
