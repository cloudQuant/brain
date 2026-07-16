from __future__ import annotations

from datetime import datetime

from sqlalchemy import (
    DateTime,
    ForeignKey,
    Index,
    Integer,
    JSON,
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


class AchievementDefinitionModel(Base):
    __tablename__ = "achievement_definitions"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    title: Mapped[str] = mapped_column(String(120), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    category: Mapped[str] = mapped_column(String(32), nullable=False)
    icon: Mapped[str] = mapped_column(String(16), nullable=False)
    criteria: Mapped[dict[str, object]] = mapped_column(JSON, nullable=False)
    sort_order: Mapped[int] = mapped_column(Integer, nullable=False)


class UserAchievementModel(Base, TimestampMixin):
    __tablename__ = "user_achievements"
    __table_args__ = (
        UniqueConstraint("user_id", "achievement_id", name="uq_user_achievement"),
        Index("ix_user_achievements_user_unlocked", "user_id", "unlocked_at"),
    )

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    user_id: Mapped[str] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    achievement_id: Mapped[str] = mapped_column(String(64), nullable=False)
    unlocked_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    metadata: Mapped[dict[str, object]] = mapped_column(
        JSON, nullable=False, default=dict
    )


class BaselineProfileModel(Base, TimestampMixin):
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
    baseline_status: Mapped[str] = mapped_column(
        String(32), nullable=False, default="complete"
    )
    recommended_level: Mapped[dict[str, object]] = mapped_column(
        JSON, nullable=False, default=dict
    )
    self_report: Mapped[dict[str, object]] = mapped_column(
        JSON, nullable=False, default=dict
    )


class ReminderPreferenceModel(Base, TimestampMixin):
    __tablename__ = "reminder_preferences"
    __table_args__ = (
        UniqueConstraint("user_id", name="uq_reminder_preferences_user"),
    )

    user_id: Mapped[str] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), primary_key=True
    )
    enabled: Mapped[bool] = mapped_column(
        DateTime, nullable=False, default=False  # placeholder
    )
    preferred_time: Mapped[str] = mapped_column(String(8), nullable=False, default="09:00")
    timezone: Mapped[str] = mapped_column(String(64), nullable=False, default="UTC")
    days_of_week: Mapped[dict[str, object]] = mapped_column(
        JSON, nullable=False, default=lambda: [1, 2, 3, 4, 5, 6, 7]
    )
    message_template: Mapped[str] = mapped_column(
        String(255), nullable=False, default="该训练大脑啦！💪"
    )
    sound_enabled: Mapped[bool] = mapped_column(
        DateTime, nullable=False, default=True  # placeholder
    )
