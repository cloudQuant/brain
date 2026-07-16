from __future__ import annotations

from datetime import timezone, datetime, timedelta
from collections import defaultdict

from app.domains.gamification.models import StreakInfo, AchievementDefinition, UserAchievement, new_id
from app.domains.gamification.seed import ACHIEVEMENT_DEFINITIONS
from app.domains.training.telemetry import Telemetry


class StreakEngine:
    """计算和维护用户训练连胜。"""

    def __init__(self, telemetry: Telemetry):
        self._telemetry = telemetry

    def calculate_streak(self, user_id: str) -> StreakInfo:
        """从 MongoDB 会话记录计算当前连胜和最长期。"""
        sessions = self._telemetry.completed_sessions_for_user(user_id)
        if not sessions:
            return StreakInfo(
                user_id=user_id, current_streak=0, longest_streak=0,
                last_training_date="", streak_freeze_count=0,
            )

        # Group by date
        dates = sorted(set(
            s.completed_at.date().isoformat()
            for s in sessions if s.completed_at
        ))
        if not dates:
            return StreakInfo(
                user_id=user_id, current_streak=0, longest_streak=0,
                last_training_date="", streak_freeze_count=0,
            )

        current = self._compute_current_streak(dates)
        longest = self._compute_longest_streak(dates)
        return StreakInfo(
            user_id=user_id,
            current_streak=current,
            longest_streak=longest,
            last_training_date=dates[-1],
            streak_freeze_count=0,
        )

    def _compute_current_streak(self, dates: list[str]) -> int:
        """计算当前连胜天数。"""
        if not dates:
            return 0
        today = datetime.now(timezone.utc).date().isoformat()
        yesterday = (datetime.now(timezone.utc) - timedelta(days=1)).date().isoformat()

        if dates[-1] != today and dates[-1] != yesterday:
            return 0

        count = 1
        for i in range(len(dates) - 2, -1, -1):
            expected = (
                datetime.strptime(dates[i + 1], "%Y-%m-%d") - timedelta(days=1)
            ).date().isoformat()
            if dates[i] == expected:
                count += 1
            else:
                break
        return count

    def _compute_longest_streak(self, dates: list[str]) -> int:
        """计算历史最长连胜。"""
        if not dates:
            return 0

        max_streak = 1
        current_streak = 1

        for i in range(1, len(dates)):
            expected = (
                datetime.strptime(dates[i - 1], "%Y-%m-%d") + timedelta(days=1)
            ).date().isoformat()
            if dates[i] == expected:
                current_streak += 1
                max_streak = max(max_streak, current_streak)
            else:
                current_streak = 1

        return max_streak

    def check_and_unlock(
        self,
        user_id: str,
        streak: StreakInfo,
        completed_sessions: int,
    ) -> list[UserAchievement]:
        """检查并解锁符合条件的徽章。"""
        unlocked = []
        for definition in ACHIEVEMENT_DEFINITIONS:
            if self._meets_criteria(definition, streak, completed_sessions):
                unlocked.append(UserAchievement(
                    id=new_id("achievement"),
                    user_id=user_id,
                    achievement_id=definition.id,
                    unlocked_at=datetime.now(timezone.utc),
                ))
        return unlocked

    def _meets_criteria(
        self, definition: AchievementDefinition, streak: StreakInfo, completed_sessions: int
    ) -> bool:
        criteria = definition.criteria
        if "streak_days" in criteria:
            return streak.current_streak >= criteria["streak_days"]
        if "min_sessions" in criteria:
            return completed_sessions >= criteria["min_sessions"]
        if "domains_trained" in criteria:
            return True  # Will be filled in by caller
        if "perfect_session" in criteria:
            return False  # Handled separately
        if "early_morning_streak" in criteria:
            return False  # Handled separately
        if "late_night_session" in criteria:
            return False  # Handled separately
        return False
