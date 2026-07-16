from __future__ import annotations

from datetime import datetime

from sqlalchemy import (
    JSON,
    Boolean,
    Date,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


class Base(DeclarativeBase):
    pass


class TimestampMixin:
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )


class User(Base, TimestampMixin):
    __tablename__ = "users"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    email: Mapped[str] = mapped_column(String(320), nullable=False, unique=True, index=True)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="active")

    profile: Mapped[UserProfile] = relationship(
        back_populates="user", cascade="all, delete-orphan"
    )


class UserProfile(Base):
    __tablename__ = "user_profiles"

    user_id: Mapped[str] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), primary_key=True
    )
    display_name: Mapped[str] = mapped_column(String(120), nullable=False, default="")
    birth_year: Mapped[int | None] = mapped_column(Integer)
    preferences_json: Mapped[dict[str, object]] = mapped_column(
        JSON, nullable=False, default=dict
    )
    baseline_status: Mapped[str] = mapped_column(
        String(32), nullable=False, default="not_started"
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )

    user: Mapped[User] = relationship(back_populates="profile")


class TaskCatalog(Base, TimestampMixin):
    __tablename__ = "task_catalog"
    __table_args__ = (
        UniqueConstraint("slug", "version", name="uq_task_catalog_slug_version"),
    )

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    slug: Mapped[str] = mapped_column(String(80), nullable=False)
    version: Mapped[str] = mapped_column(String(32), nullable=False)
    domain: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    status: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    metadata_json: Mapped[dict[str, object]] = mapped_column(JSON, nullable=False)


class DailyPlan(Base, TimestampMixin):
    __tablename__ = "daily_plans"
    __table_args__ = (
        UniqueConstraint("user_id", "plan_date", name="uq_daily_plans_user_date"),
        Index("ix_daily_plans_user_status", "user_id", "status"),
    )

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    user_id: Mapped[str] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    plan_date: Mapped[datetime] = mapped_column(Date, nullable=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="ready")
    estimated_minutes: Mapped[int] = mapped_column(Integer, nullable=False)


class DailyPlanItem(Base):
    __tablename__ = "daily_plan_items"
    __table_args__ = (
        UniqueConstraint("plan_id", "sequence", name="uq_daily_plan_items_sequence"),
    )

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    plan_id: Mapped[str] = mapped_column(
        ForeignKey("daily_plans.id", ondelete="CASCADE"), nullable=False
    )
    task_slug: Mapped[str] = mapped_column(String(80), nullable=False)
    task_version: Mapped[str] = mapped_column(String(32), nullable=False)
    sequence: Mapped[int] = mapped_column(Integer, nullable=False)
    domain: Mapped[str] = mapped_column(String(64), nullable=False)
    estimated_minutes: Mapped[int] = mapped_column(Integer, nullable=False)
    config_json: Mapped[dict[str, object]] = mapped_column(JSON, nullable=False)


class SessionSummary(Base, TimestampMixin):
    __tablename__ = "session_summaries"
    __table_args__ = (
        Index("ix_session_summaries_user_started", "user_id", "started_at"),
    )

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    user_id: Mapped[str] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    daily_plan_id: Mapped[str | None] = mapped_column(
        ForeignKey("daily_plans.id", ondelete="SET NULL")
    )
    mongo_session_id: Mapped[str] = mapped_column(String(96), nullable=False, unique=True)
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    status: Mapped[str] = mapped_column(String(32), nullable=False)
    total_minutes: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    accuracy: Mapped[float | None] = mapped_column(Float)
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class DifficultySnapshot(Base):
    __tablename__ = "difficulty_snapshots"
    __table_args__ = (
        UniqueConstraint("user_id", "task_slug", name="uq_difficulty_snapshots_user_task"),
    )

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    user_id: Mapped[str] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    task_slug: Mapped[str] = mapped_column(String(80), nullable=False)
    level: Mapped[int] = mapped_column(Integer, nullable=False)
    policy_version: Mapped[str] = mapped_column(String(64), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )


class ConsentGrant(Base, TimestampMixin):
    __tablename__ = "consent_grants"
    __table_args__ = (
        Index("ix_consent_grants_user_status", "user_id", "status"),
    )

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    user_id: Mapped[str] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    viewer_user_id: Mapped[str] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    scope: Mapped[str] = mapped_column(String(80), nullable=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False)


class FamilyViewer(Base, TimestampMixin):
    __tablename__ = "family_viewers"
    __table_args__ = (
        UniqueConstraint("user_id", "viewer_user_id", name="uq_family_viewers_user_viewer"),
    )

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    user_id: Mapped[str] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    viewer_user_id: Mapped[str] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    relationship: Mapped[str] = mapped_column(String(80), nullable=False, default="family")
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="active")


class FeatureFlag(Base):
    __tablename__ = "feature_flags"

    key: Mapped[str] = mapped_column(String(120), primary_key=True)
    enabled: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    description: Mapped[str] = mapped_column(String(255), nullable=False, default="")
    config_json: Mapped[dict[str, object]] = mapped_column(
        JSON, nullable=False, default=dict
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )


class ContentClaim(Base, TimestampMixin):
    __tablename__ = "content_claims"
    __table_args__ = (
        UniqueConstraint(
            "claim_key", "version", "locale", name="uq_content_claims_key_version_locale"
        ),
    )

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    claim_key: Mapped[str] = mapped_column(String(120), nullable=False)
    version: Mapped[str] = mapped_column(String(32), nullable=False)
    locale: Mapped[str] = mapped_column(String(16), nullable=False, default="zh-CN")
    body: Mapped[str] = mapped_column(Text, nullable=False)
    disclaimer: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="active")


class ExportJob(Base, TimestampMixin):
    __tablename__ = "export_jobs"
    __table_args__ = (
        Index("ix_export_jobs_user_status", "user_id", "status"),
    )

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    user_id: Mapped[str] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    status: Mapped[str] = mapped_column(String(32), nullable=False)
    file_url: Mapped[str | None] = mapped_column(String(1024))
    expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class AuditLog(Base, TimestampMixin):
    __tablename__ = "audit_logs"
    __table_args__ = (
        Index("ix_audit_logs_user_created", "user_id", "created_at"),
    )

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    user_id: Mapped[str | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL")
    )
    action: Mapped[str] = mapped_column(String(120), nullable=False)
    resource_type: Mapped[str] = mapped_column(String(120), nullable=False)
    resource_id: Mapped[str | None] = mapped_column(String(120))
    metadata_json: Mapped[dict[str, object]] = mapped_column(
        JSON, nullable=False, default=dict
    )


class RefreshToken(Base, TimestampMixin):
    """Stored refresh tokens for rotation and revocation (EPIC-3 v1)."""

    __tablename__ = "refresh_tokens"
    __table_args__ = (
        Index("ix_refresh_tokens_user_expires", "user_id", "expires_at"),
        Index("ix_refresh_tokens_jti_expires", "jti", "expires_at"),
    )

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    user_id: Mapped[str] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    jti: Mapped[str] = mapped_column(String(64), nullable=False, unique=True, index=True)
    hashed_token: Mapped[str] = mapped_column(String(255), nullable=False)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    device_info: Mapped[str | None] = mapped_column(String(255), nullable=True)


class BaselineProfile(Base, TimestampMixin):
    """Baseline assessment profile (EPIC-1)."""

    __tablename__ = "baseline_profiles"
    __table_args__ = (
        UniqueConstraint("user_id", name="uq_baseline_profiles_user"),
        Index("ix_baseline_profiles_user_status", "user_id", "baseline_status"),
    )

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    user_id: Mapped[str] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), nullable=False, unique=True
    )
    assessed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    domain_scores: Mapped[dict[str, object]] = mapped_column(JSON, nullable=False, default=dict)
    baseline_status: Mapped[str] = mapped_column(String(32), nullable=False, default="complete")
    recommended_level: Mapped[dict[str, object]] = mapped_column(JSON, nullable=False, default=dict)
    self_report: Mapped[dict[str, object]] = mapped_column(JSON, nullable=False, default=dict)


class ReminderPreference(Base, TimestampMixin):
    """User reminder preferences (EPIC-3)."""

    __tablename__ = "reminder_preferences"
    __table_args__ = (
        UniqueConstraint("user_id", name="uq_reminder_preferences_user"),
    )

    user_id: Mapped[str] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), primary_key=True
    )
    enabled: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    preferred_time: Mapped[str] = mapped_column(String(8), nullable=False, default="09:00")
    timezone: Mapped[str] = mapped_column(String(64), nullable=False, default="UTC")
    days_of_week: Mapped[dict[str, object]] = mapped_column(
        JSON, nullable=False, default=lambda: [1, 2, 3, 4, 5, 6, 7]
    )
    message_template: Mapped[str] = mapped_column(
        String(255), nullable=False, default="该训练大脑啦！💪"  # noqa: RUF001
    )
    sound_enabled: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)


class MoodEntry(Base, TimestampMixin):
    """Mood and wellbeing entries (EPIC-10)."""

    __tablename__ = "mood_entries"
    __table_args__ = (
        Index("ix_mood_entries_user_created", "user_id", "created_at"),
    )

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    user_id: Mapped[str] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    mood_score: Mapped[int] = mapped_column(Integer, nullable=False, default=3)
    energy_level: Mapped[int] = mapped_column(Integer, nullable=False, default=3)
    stress_level: Mapped[int] = mapped_column(Integer, nullable=False, default=3)
    sleep_hours: Mapped[float | None] = mapped_column(Float)
    sleep_quality: Mapped[int | None] = mapped_column(Integer)
    tags: Mapped[dict[str, object]] = mapped_column(JSON, nullable=False, default=list)
    note: Mapped[str | None] = mapped_column(Text)


class DataRetention(Base, TimestampMixin):
    """Data retention settings (EPIC-12)."""

    __tablename__ = "data_retention"
    __table_args__ = (
        UniqueConstraint("user_id", name="uq_data_retention_user"),
    )

    user_id: Mapped[str] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), primary_key=True
    )
    retention_days: Mapped[int] = mapped_column(Integer, nullable=False, default=365)
    auto_delete_after: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class AchievementDefinition(Base):
    """Badge definitions (EPIC-2). Read-only seed data."""

    __tablename__ = "achievement_definitions"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    title: Mapped[str] = mapped_column(String(120), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    category: Mapped[str] = mapped_column(String(32), nullable=False, default="milestone")
    icon: Mapped[str] = mapped_column(String(16), nullable=False, default="🏅")
    criteria_json: Mapped[dict[str, object]] = mapped_column(
        JSON, nullable=False, default=dict
    )
    sort_order: Mapped[int] = mapped_column(Integer, nullable=False, default=0)


class UserAchievement(Base, TimestampMixin):
    """User-unlocked achievements (EPIC-2)."""

    __tablename__ = "user_achievements"
    __table_args__ = (
        UniqueConstraint("user_id", "achievement_id", name="uq_user_achievements_user_achievement"),
        Index("ix_user_achievements_user_created", "user_id", "created_at"),
    )

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    user_id: Mapped[str] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    achievement_id: Mapped[str] = mapped_column(
        ForeignKey("achievement_definitions.id", ondelete="RESTRICT"), nullable=False
    )
    unlocked_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    metadata_json: Mapped[dict[str, object]] = mapped_column(JSON, nullable=False, default=dict)
