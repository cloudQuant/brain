from __future__ import annotations

from dataclasses import dataclass, field
from datetime import timezone, datetime
import uuid


def new_id(prefix: str) -> str:
    return f"{prefix}_{uuid.uuid4().hex}"


@dataclass(frozen=True)
class AchievementDefinition:
    id: str
    title: str
    description: str
    category: str  # "streak" | "milestone" | "social" | "exploration" | "habit"
    icon: str
    criteria: dict[str, object]
    sort_order: int


@dataclass(frozen=True)
class UserAchievement:
    id: str
    user_id: str
    achievement_id: str
    unlocked_at: datetime
    metadata: dict[str, object] = field(default_factory=dict)


@dataclass(frozen=True)
class StreakInfo:
    user_id: str
    current_streak: int
    longest_streak: int
    last_training_date: str  # YYYY-MM-DD
    streak_freeze_count: int = 0
