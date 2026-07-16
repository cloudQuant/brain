from __future__ import annotations

from app.domains.gamification.models import AchievementDefinition

ACHIEVEMENT_DEFINITIONS: tuple[AchievementDefinition, ...] = (
    AchievementDefinition(
        "first_session", "初次尝试", "完成第一次训练", "milestone", "🎯",
        {"min_sessions": 1}, 1,
    ),
    AchievementDefinition(
        "streak_3", "三日连训", "连续训练 3 天", "streak", "🔥",
        {"streak_days": 3}, 2,
    ),
    AchievementDefinition(
        "streak_7", "一周达人", "连续训练 7 天", "streak", "🏆",
        {"streak_days": 7}, 3,
    ),
    AchievementDefinition(
        "streak_30", "月度冠军", "连续训练 30 天", "streak", "👑",
        {"streak_days": 30}, 4,
    ),
    AchievementDefinition(
        "session_10", "十分耕耘", "累计完成 10 次训练", "milestone", "💪",
        {"min_sessions": 10}, 5,
    ),
    AchievementDefinition(
        "session_100", "百分成就", "累计完成 100 次训练", "milestone", "⭐",
        {"min_sessions": 100}, 6,
    ),
    AchievementDefinition(
        "all_domains", "全面发展", "完成所有认知域的训练", "exploration", "🌈",
        {"domains_trained": 5}, 7,
    ),
    AchievementDefinition(
        "perfect_score", "完美表现", "单次训练准确率 100%", "milestone", "✨",
        {"perfect_session": True}, 8,
    ),
    AchievementDefinition(
        "early_bird", "晨练达人", "连续 5 天在 8 点前训练", "habit", "🌅",
        {"early_morning_streak": 5}, 9,
    ),
    AchievementDefinition(
        "night_owl", "夜猫子", "在午夜后完成训练", "habit", "🦉",
        {"late_night_session": True}, 10,
    ),
)
