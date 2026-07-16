"""add v2 features tables

Revision ID: 202607130001
Revises: 202607010001
Create Date: 2026-07-13 21:00:00.000000
"""

from __future__ import annotations

import sqlalchemy as sa
from sqlalchemy.dialects import mysql

from alembic import op

revision = "202607130001"
down_revision = "202607010001"
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    existing_tables = set(inspector.get_table_names())
    dialect_name = getattr(getattr(bind, "dialect", None), "name", None)

    if "baseline_profiles" not in existing_tables:
        op.create_table(
            "baseline_profiles",
            sa.Column("id", sa.String(64), primary_key=True),
            sa.Column("user_id", sa.String(64), nullable=False, unique=True),
            sa.Column("assessed_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("domain_scores", sa.JSON(), nullable=False),
            sa.Column("baseline_status", sa.String(32), nullable=False),
            sa.Column("recommended_level", sa.JSON(), nullable=False),
            sa.Column("self_report", sa.JSON(), nullable=False),
            sa.Column("created_at", sa.DateTime(timezone=True)),
            sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
            sa.Index(
                "ix_baseline_profiles_user_status", "user_id", "baseline_status"
            ),
        )
        if dialect_name == "mysql":
            op.execute(
                "ALTER TABLE baseline_profiles MODIFY COLUMN domain_scores "
                "JSON NOT NULL DEFAULT (CAST('{}' AS JSON))"
            )
            op.execute(
                "ALTER TABLE baseline_profiles MODIFY COLUMN baseline_status "
                "VARCHAR(32) NOT NULL DEFAULT 'complete'"
            )
            op.execute(
                "ALTER TABLE baseline_profiles MODIFY COLUMN recommended_level "
                "JSON NOT NULL DEFAULT (CAST('{}' AS JSON))"
            )
            op.execute(
                "ALTER TABLE baseline_profiles MODIFY COLUMN self_report "
                "JSON NOT NULL DEFAULT (CAST('{}' AS JSON))"
            )
            op.execute(
                "ALTER TABLE baseline_profiles MODIFY COLUMN created_at "
                "DATETIME DEFAULT CURRENT_TIMESTAMP"
            )

    if "achievement_definitions" not in existing_tables:
        op.create_table(
            "achievement_definitions",
            sa.Column("id", sa.String(64), primary_key=True),
            sa.Column("title", sa.String(120), nullable=False),
            sa.Column("description", sa.Text(), nullable=False),
            sa.Column("category", sa.String(32), nullable=False),
            sa.Column("icon", sa.String(16), nullable=False),
            sa.Column("criteria_json", sa.JSON(), nullable=False),
            sa.Column("sort_order", sa.Integer(), nullable=False),
        )
        if dialect_name == "mysql":
            op.execute(
                "ALTER TABLE achievement_definitions MODIFY COLUMN category "
                "VARCHAR(32) NOT NULL DEFAULT 'milestone'"
            )
            op.execute(
                "ALTER TABLE achievement_definitions MODIFY COLUMN criteria_json "
                "JSON NOT NULL DEFAULT (CAST('{}' AS JSON))"
            )
            op.execute(
                "ALTER TABLE achievement_definitions MODIFY COLUMN sort_order "
                "INT NOT NULL DEFAULT 0"
            )

    if "user_achievements" not in existing_tables:
        op.create_table(
            "user_achievements",
            sa.Column("id", sa.String(64), primary_key=True),
            sa.Column("user_id", sa.String(64), nullable=False),
            sa.Column("achievement_id", sa.String(64), nullable=False),
            sa.Column("unlocked_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("created_at", sa.DateTime(timezone=True)),
            sa.Column("metadata_json", sa.JSON(), nullable=False),
            sa.ForeignKeyConstraint(
                ["user_id"], ["users.id"], ondelete="CASCADE"
            ),
            sa.ForeignKeyConstraint(
                ["achievement_id"],
                ["achievement_definitions.id"],
                ondelete="RESTRICT",
            ),
            sa.UniqueConstraint(
                "user_id",
                "achievement_id",
                name="uq_user_achievements_user_achievement",
            ),
            sa.Index(
                "ix_user_achievements_user_created", "user_id", "created_at"
            ),
        )
        if dialect_name == "mysql":
            op.execute(
                "ALTER TABLE user_achievements MODIFY COLUMN created_at "
                "DATETIME DEFAULT CURRENT_TIMESTAMP"
            )
            op.execute(
                "ALTER TABLE user_achievements MODIFY COLUMN metadata_json "
                "JSON NOT NULL DEFAULT (CAST('{}' AS JSON))"
            )

    if "reminder_preferences" not in existing_tables:
        op.create_table(
            "reminder_preferences",
            sa.Column("user_id", sa.String(64), primary_key=True),
            sa.Column("enabled", sa.Boolean(), nullable=False),
            sa.Column("preferred_time", sa.String(8), nullable=False),
            sa.Column("timezone", sa.String(64), nullable=False),
            sa.Column("days_of_week", sa.JSON(), nullable=False),
            sa.Column("message_template", sa.String(255), nullable=False),
            sa.Column("sound_enabled", sa.Boolean(), nullable=False),
            sa.Column("created_at", sa.DateTime(timezone=True)),
            sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        )
        if dialect_name == "mysql":
            op.execute(
                "ALTER TABLE reminder_preferences MODIFY COLUMN enabled "
                "BOOLEAN NOT NULL DEFAULT FALSE"
            )
            op.execute(
                "ALTER TABLE reminder_preferences MODIFY COLUMN preferred_time "
                "VARCHAR(8) NOT NULL DEFAULT '09:00'"
            )
            op.execute(
                "ALTER TABLE reminder_preferences MODIFY COLUMN timezone "
                "VARCHAR(64) NOT NULL DEFAULT 'UTC'"
            )
            op.execute(
                "ALTER TABLE reminder_preferences MODIFY COLUMN days_of_week "
                "JSON NOT NULL DEFAULT (CAST('[1,2,3,4,5,6,7]' AS JSON))"
            )
            op.execute(
                "ALTER TABLE reminder_preferences MODIFY COLUMN message_template "
                "VARCHAR(255) NOT NULL DEFAULT '该训练大脑啦！'"  # noqa: RUF001
            )
            op.execute(
                "ALTER TABLE reminder_preferences MODIFY COLUMN sound_enabled "
                "BOOLEAN NOT NULL DEFAULT TRUE"
            )
            op.execute(
                "ALTER TABLE reminder_preferences MODIFY COLUMN created_at "
                "DATETIME DEFAULT CURRENT_TIMESTAMP"
            )

    if "mood_entries" not in existing_tables:
        op.create_table(
            "mood_entries",
            sa.Column("id", sa.String(64), primary_key=True),
            sa.Column("user_id", sa.String(64), nullable=False),
            sa.Column("mood_score", sa.Integer(), nullable=False),
            sa.Column("energy_level", sa.Integer(), nullable=False),
            sa.Column("stress_level", sa.Integer(), nullable=False),
            sa.Column("sleep_hours", sa.Float()),
            sa.Column("sleep_quality", sa.Integer()),
            sa.Column("tags", sa.JSON(), nullable=False),
            sa.Column("note", sa.Text()),
            sa.Column("created_at", sa.DateTime(timezone=True)),
            sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
            sa.Index("ix_mood_entries_user_created", "user_id", "created_at"),
        )
        if dialect_name == "mysql":
            op.execute(
                "ALTER TABLE mood_entries MODIFY COLUMN mood_score "
                "INT NOT NULL DEFAULT 3"
            )
            op.execute(
                "ALTER TABLE mood_entries MODIFY COLUMN energy_level "
                "INT NOT NULL DEFAULT 3"
            )
            op.execute(
                "ALTER TABLE mood_entries MODIFY COLUMN stress_level "
                "INT NOT NULL DEFAULT 3"
            )
            op.execute(
                "ALTER TABLE mood_entries MODIFY COLUMN tags "
                "JSON NOT NULL DEFAULT (CAST('[]' AS JSON))"
            )
            op.execute(
                "ALTER TABLE mood_entries MODIFY COLUMN created_at "
                "DATETIME DEFAULT CURRENT_TIMESTAMP"
            )

    if "data_retention" not in existing_tables:
        op.create_table(
            "data_retention",
            sa.Column("user_id", sa.String(64), primary_key=True),
            sa.Column("retention_days", sa.Integer(), nullable=False),
            sa.Column("auto_delete_after", sa.DateTime(timezone=True)),
            sa.Column("created_at", sa.DateTime(timezone=True)),
            sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        )
        if dialect_name == "mysql":
            op.execute(
                "ALTER TABLE data_retention MODIFY COLUMN retention_days "
                "INT NOT NULL DEFAULT 365"
            )
            op.execute(
                "ALTER TABLE data_retention MODIFY COLUMN created_at "
                "DATETIME DEFAULT CURRENT_TIMESTAMP"
            )

    if "session_summaries" in existing_tables and dialect_name == "mysql":
        op.alter_column(
            "session_summaries",
            "total_minutes",
            existing_type=mysql.INTEGER(),
            server_default="0",
        )


def downgrade() -> None:
    existing_tables = set(sa.inspect(op.get_bind()).get_table_names())
    for table_name in (
        "data_retention",
        "mood_entries",
        "reminder_preferences",
        "user_achievements",
        "achievement_definitions",
        "baseline_profiles",
    ):
        if table_name in existing_tables:
            op.drop_table(table_name)
