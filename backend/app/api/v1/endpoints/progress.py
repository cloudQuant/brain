"""Progress tracking and data export endpoints."""
from __future__ import annotations

from zoneinfo import ZoneInfoNotFoundError

from fastapi import APIRouter, Depends, Query, Request

from app.api.v1._shared import ALL_TASKS, current_user, data, store_from
from app.core.errors import AppError
from app.domains.training.scoring import (
    calendar_days_for_month,
    compute_radar_chart_data,
    compute_trend_analysis,
    domain_trend_rows,
    task_result_rows,
)
from app.domains.users.models import UserRecord

router = APIRouter()


@router.get("/progress/calendar")
def progress_calendar(
    request: Request,
    month: str = Query(pattern=r"^\d{4}-(0[1-9]|1[0-2])$"),
    utc_offset_minutes: int = Query(default=0, ge=-840, le=840),
    timezone_name: str | None = Query(
        default=None, alias="timezone", min_length=1, max_length=64
    ),
    user: UserRecord = Depends(current_user),
) -> dict[str, object]:
    store = store_from(request)
    try:
        days = calendar_days_for_month(
            store.sessions_for_user(user.id),
            month=month,
            utc_offset_minutes=utc_offset_minutes,
            timezone_name=timezone_name,
        )
    except (ZoneInfoNotFoundError, ValueError) as exc:
        raise AppError(
            code="validation_error",
            message="timezone must be a valid IANA timezone name",
            status_code=422,
            details=[{"field": "timezone", "message": "invalid IANA timezone"}],
        ) from exc
    return data({
        "month": month,
        "days": days,
    })


@router.get("/progress/summary")
def progress_summary(
    request: Request, user: UserRecord = Depends(current_user),
    limit: int = Query(default=100, ge=1, le=500),
) -> dict[str, object]:
    store = store_from(request)
    sessions = store.completed_sessions_for_user(user.id)
    progress_sessions = store.sessions_with_completed_task_runs_for_user(user.id)
    trials = [trial for session in sessions for trial in session.all_trials()]
    correct = sum(1 for trial in trials if trial.correct)
    accuracy = round(correct / len(trials), 4) if trials else None
    score = 50 if accuracy is None else round(50 + (accuracy * 30) + min(len(sessions), 20), 1)
    return data({
        "user_id": user.id, "completed_sessions": len(sessions),
        "trial_count": len(trials), "overall_accuracy": accuracy,
        "domains": domain_trend_rows(progress_sessions, ALL_TASKS),
        "task_results": task_result_rows(progress_sessions, ALL_TASKS, limit=limit),
        "brain_health_lite": {"score": score, "trend": "insufficient_data" if len(sessions) < 3 else "stable",
                              "disclaimer": "仅用于个人趋势跟踪，不用于诊断、治疗或疾病风险判断。"},
    })

@router.get("/progress/radar")
def get_radar_data(request: Request, user: UserRecord = Depends(current_user)) -> dict[str, object]:
    store = store_from(request)
    sessions = store.completed_sessions_for_user(user.id)
    result = compute_radar_chart_data(sessions, ALL_TASKS)
    return data(result)


@router.get("/progress/trends")
def get_trend_analysis(request: Request, user: UserRecord = Depends(current_user)) -> dict[str, object]:
    store = store_from(request)
    sessions = store.completed_sessions_for_user(user.id)
    result = compute_trend_analysis(sessions, ALL_TASKS)
    return data(result)


@router.post("/data/export")
def export_data(request: Request, user: UserRecord = Depends(current_user)) -> dict[str, object]:
    store = store_from(request)
    export = store.create_export(user.id)
    store.write_audit(user_id=user.id, action="export_data", resource_type="user", resource_id=user.id)
    return data(export)
