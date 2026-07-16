"""initial BrainDaily relational schema

Revision ID: 202607010001
Revises:
Create Date: 2026-07-01
"""

from __future__ import annotations

import sqlalchemy as sa

from alembic import op

revision = "202607010001"
down_revision = None
branch_labels = None
depends_on = None


def _create_table_if_missing(
    existing_tables: set[str], table_name: str, *elements: object
) -> bool:
    if table_name in existing_tables:
        return False
    op.create_table(table_name, *elements)
    return True


def upgrade() -> None:
    existing_tables = set(sa.inspect(op.get_bind()).get_table_names())

    if _create_table_if_missing(
        existing_tables,
        "users",
        sa.Column("id", sa.String(64), primary_key=True),
        sa.Column("email", sa.String(320), nullable=False),
        sa.Column("password_hash", sa.String(255), nullable=False),
        sa.Column("status", sa.String(32), nullable=False, server_default="active"),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.UniqueConstraint("email", name="uq_users_email"),
    ):
        op.create_index("ix_users_email", "users", ["email"])

    _create_table_if_missing(
        existing_tables,
        "user_profiles",
        sa.Column(
            "user_id",
            sa.String(64),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            primary_key=True,
        ),
        sa.Column("display_name", sa.String(120), nullable=False, server_default=""),
        sa.Column("birth_year", sa.Integer()),
        sa.Column("preferences_json", sa.JSON(), nullable=False),
        sa.Column(
            "baseline_status",
            sa.String(32),
            nullable=False,
            server_default="not_started",
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
    )

    if _create_table_if_missing(
        existing_tables,
        "task_catalog",
        sa.Column("id", sa.String(64), primary_key=True),
        sa.Column("slug", sa.String(80), nullable=False),
        sa.Column("version", sa.String(32), nullable=False),
        sa.Column("domain", sa.String(64), nullable=False),
        sa.Column("status", sa.String(32), nullable=False),
        sa.Column("metadata_json", sa.JSON(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.UniqueConstraint(
            "slug", "version", name="uq_task_catalog_slug_version"
        ),
    ):
        op.create_index("ix_task_catalog_domain", "task_catalog", ["domain"])
        op.create_index("ix_task_catalog_status", "task_catalog", ["status"])

    if _create_table_if_missing(
        existing_tables,
        "daily_plans",
        sa.Column("id", sa.String(64), primary_key=True),
        sa.Column(
            "user_id",
            sa.String(64),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("plan_date", sa.Date(), nullable=False),
        sa.Column("status", sa.String(32), nullable=False, server_default="ready"),
        sa.Column("estimated_minutes", sa.Integer(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.UniqueConstraint("user_id", "plan_date", name="uq_daily_plans_user_date"),
    ):
        op.create_index(
            "ix_daily_plans_user_status", "daily_plans", ["user_id", "status"]
        )

    _create_table_if_missing(
        existing_tables,
        "daily_plan_items",
        sa.Column("id", sa.String(64), primary_key=True),
        sa.Column(
            "plan_id",
            sa.String(64),
            sa.ForeignKey("daily_plans.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("task_slug", sa.String(80), nullable=False),
        sa.Column("task_version", sa.String(32), nullable=False),
        sa.Column("sequence", sa.Integer(), nullable=False),
        sa.Column("domain", sa.String(64), nullable=False),
        sa.Column("estimated_minutes", sa.Integer(), nullable=False),
        sa.Column("config_json", sa.JSON(), nullable=False),
        sa.UniqueConstraint(
            "plan_id", "sequence", name="uq_daily_plan_items_sequence"
        ),
    )

    if _create_table_if_missing(
        existing_tables,
        "session_summaries",
        sa.Column("id", sa.String(64), primary_key=True),
        sa.Column(
            "user_id",
            sa.String(64),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "daily_plan_id",
            sa.String(64),
            sa.ForeignKey("daily_plans.id", ondelete="SET NULL"),
        ),
        sa.Column("mongo_session_id", sa.String(96), nullable=False),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("completed_at", sa.DateTime(timezone=True)),
        sa.Column("status", sa.String(32), nullable=False),
        sa.Column("total_minutes", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("accuracy", sa.Float()),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.UniqueConstraint(
            "mongo_session_id", name="uq_session_summaries_mongo_session_id"
        ),
    ):
        op.create_index(
            "ix_session_summaries_user_started",
            "session_summaries",
            ["user_id", "started_at"],
        )

    _create_table_if_missing(
        existing_tables,
        "difficulty_snapshots",
        sa.Column("id", sa.String(64), primary_key=True),
        sa.Column(
            "user_id",
            sa.String(64),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("task_slug", sa.String(80), nullable=False),
        sa.Column("level", sa.Integer(), nullable=False),
        sa.Column("policy_version", sa.String(64), nullable=False),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.UniqueConstraint(
            "user_id", "task_slug", name="uq_difficulty_snapshots_user_task"
        ),
    )

    if _create_table_if_missing(
        existing_tables,
        "consent_grants",
        sa.Column("id", sa.String(64), primary_key=True),
        sa.Column(
            "user_id",
            sa.String(64),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "viewer_user_id",
            sa.String(64),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("scope", sa.String(80), nullable=False),
        sa.Column("status", sa.String(32), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
    ):
        op.create_index(
            "ix_consent_grants_user_status",
            "consent_grants",
            ["user_id", "status"],
        )

    _create_table_if_missing(
        existing_tables,
        "family_viewers",
        sa.Column("id", sa.String(64), primary_key=True),
        sa.Column(
            "user_id",
            sa.String(64),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "viewer_user_id",
            sa.String(64),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "relationship", sa.String(80), nullable=False, server_default="family"
        ),
        sa.Column("status", sa.String(32), nullable=False, server_default="active"),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.UniqueConstraint(
            "user_id", "viewer_user_id", name="uq_family_viewers_user_viewer"
        ),
    )

    _create_table_if_missing(
        existing_tables,
        "feature_flags",
        sa.Column("key", sa.String(120), primary_key=True),
        sa.Column("enabled", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("description", sa.String(255), nullable=False, server_default=""),
        sa.Column("config_json", sa.JSON(), nullable=False),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
    )

    _create_table_if_missing(
        existing_tables,
        "content_claims",
        sa.Column("id", sa.String(64), primary_key=True),
        sa.Column("claim_key", sa.String(120), nullable=False),
        sa.Column("version", sa.String(32), nullable=False),
        sa.Column("locale", sa.String(16), nullable=False, server_default="zh-CN"),
        sa.Column("body", sa.Text(), nullable=False),
        sa.Column("disclaimer", sa.Text(), nullable=False),
        sa.Column("status", sa.String(32), nullable=False, server_default="active"),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.UniqueConstraint(
            "claim_key",
            "version",
            "locale",
            name="uq_content_claims_key_version_locale",
        ),
    )

    if _create_table_if_missing(
        existing_tables,
        "export_jobs",
        sa.Column("id", sa.String(64), primary_key=True),
        sa.Column(
            "user_id",
            sa.String(64),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("status", sa.String(32), nullable=False),
        sa.Column("file_url", sa.String(1024)),
        sa.Column("expires_at", sa.DateTime(timezone=True)),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
    ):
        op.create_index(
            "ix_export_jobs_user_status", "export_jobs", ["user_id", "status"]
        )

    if _create_table_if_missing(
        existing_tables,
        "audit_logs",
        sa.Column("id", sa.String(64), primary_key=True),
        sa.Column(
            "user_id",
            sa.String(64),
            sa.ForeignKey("users.id", ondelete="SET NULL"),
        ),
        sa.Column("action", sa.String(120), nullable=False),
        sa.Column("resource_type", sa.String(120), nullable=False),
        sa.Column("resource_id", sa.String(120)),
        sa.Column("metadata_json", sa.JSON(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
    ):
        op.create_index(
            "ix_audit_logs_user_created", "audit_logs", ["user_id", "created_at"]
        )


def downgrade() -> None:
    op.drop_index("ix_audit_logs_user_created", table_name="audit_logs")
    op.drop_table("audit_logs")
    op.drop_index("ix_export_jobs_user_status", table_name="export_jobs")
    op.drop_table("export_jobs")
    op.drop_table("content_claims")
    op.drop_table("feature_flags")
    op.drop_table("family_viewers")
    op.drop_index("ix_consent_grants_user_status", table_name="consent_grants")
    op.drop_table("consent_grants")
    op.drop_table("difficulty_snapshots")
    op.drop_index(
        "ix_session_summaries_user_started", table_name="session_summaries"
    )
    op.drop_table("session_summaries")
    op.drop_table("daily_plan_items")
    op.drop_index("ix_daily_plans_user_status", table_name="daily_plans")
    op.drop_table("daily_plans")
    op.drop_index("ix_task_catalog_status", table_name="task_catalog")
    op.drop_index("ix_task_catalog_domain", table_name="task_catalog")
    op.drop_table("task_catalog")
    op.drop_table("user_profiles")
    op.drop_index("ix_users_email", table_name="users")
    op.drop_table("users")
