"""Wellbeing endpoints: reminders, mood tracking, data retention."""
from __future__ import annotations

from fastapi import APIRouter, Depends, Query, Request, status

from app.api.v1._shared import (
    MoodEntryRequest,
    ReminderPreferenceRequest,
    current_user,
    data,
    store_from,
)
from app.domains.users.models import UserRecord

router = APIRouter()


@router.get("/reminders/preference")
def get_reminder_preference(request: Request, user: UserRecord = Depends(current_user)) -> dict[str, object]:
    pref = store_from(request).get_reminder_preference(user.id)
    return data(pref)


@router.put("/reminders/preference")
def update_reminder_preference(
    request: Request, payload: ReminderPreferenceRequest,
    user: UserRecord = Depends(current_user),
) -> dict[str, object]:
    store = store_from(request)
    pref = store.update_reminder_preference(user.id, payload.model_dump())
    return data(pref)


@router.post("/wellbeing/mood", status_code=status.HTTP_201_CREATED)
def log_mood(
    request: Request, payload: MoodEntryRequest,
    user: UserRecord = Depends(current_user),
) -> dict[str, object]:
    store = store_from(request)
    result = store.log_mood(user.id, payload.model_dump())
    return data(result)


@router.get("/wellbeing/mood/history")
def get_mood_history(
    request: Request, user: UserRecord = Depends(current_user),
    days: int = Query(default=30, ge=1, le=365),
) -> dict[str, object]:
    store = store_from(request)
    history = store.get_mood_history(user.id, days=days)
    return data(history)


@router.get("/data/retention")
def get_data_retention(request: Request, user: UserRecord = Depends(current_user)) -> dict[str, object]:
    retention = store_from(request).get_data_retention(user.id)
    return data(retention)


@router.put("/data/retention")
def update_data_retention(
    request: Request, user: UserRecord = Depends(current_user),
    days: int = Query(default=365, ge=30, le=3650),
) -> dict[str, object]:
    store = store_from(request)
    result = store.update_data_retention(user.id, days)
    return data(result)
