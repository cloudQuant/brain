"""Gamification endpoints: streak and achievements."""
from __future__ import annotations

from fastapi import APIRouter, Depends, Request

from app.api.v1._shared import current_user, data, store_from
from app.domains.users.models import UserRecord

router = APIRouter()


@router.get("/gamification/streak")
def get_streak(request: Request, user: UserRecord = Depends(current_user)) -> dict[str, object]:
    streak = store_from(request).get_streak(user.id)
    return data({
        "user_id": streak.user_id, "current_streak": streak.current_streak,
        "longest_streak": streak.longest_streak, "last_training_date": streak.last_training_date,
    })


@router.get("/gamification/achievements")
def list_achievements(request: Request, user: UserRecord = Depends(current_user)) -> dict[str, object]:
    achievements = store_from(request).list_achievements(user.id)
    return data(achievements)
