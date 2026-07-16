"""Session lifecycle endpoints: create, resume, patch, task-runs, trials, complete, offline sync."""
from __future__ import annotations

from datetime import UTC, datetime

from fastapi import APIRouter, Depends, Request, status

from app.api.v1._shared import (
    ALL_TASKS,
    SessionCreateRequest,
    SessionPatchRequest,
    TaskRunCreateRequest,
    TrialBatchRequest,
    apply_difficulty_adjustments,
    completed_session_summary,
    current_user,
    data,
    session_to_data,
    store_from,
)
from app.core.errors import AppError
from app.domains.tasks.validation import validate_trial_schema
from app.domains.training.errors import (
    SessionNotActive,
    TaskRunConflict,
    TrialIndexConflict,
)
from app.domains.training.models import TrainingIntegrityError, TrialRecord
from app.domains.users.models import UserRecord

router = APIRouter()


@router.post("/sessions", status_code=status.HTTP_201_CREATED)
def create_session(
    request: Request, payload: SessionCreateRequest,
    user: UserRecord = Depends(current_user),
) -> dict[str, object]:
    store = store_from(request)
    plan = store.get_daily_plan_by_id(payload.daily_plan_id)
    if not plan or plan.user_id != user.id:
        raise AppError(code="daily_plan_not_found", message="Daily plan not found", status_code=404)
    latest = store.latest_session_for_plan(user_id=user.id, daily_plan_id=plan.id)
    if latest:
        if latest.status == "completed":
            raise AppError(code="session_already_completed", message="今天的训练已完成，无法重复开始。", status_code=409)
        if latest.status == "interrupted":
            latest = store.resume_session(latest)
        return data(session_to_data(latest))
    session = store.create_session(user_id=user.id, daily_plan_id=payload.daily_plan_id)
    return data(session_to_data(session))


@router.get("/sessions/resumable")
def resumable_session(
    request: Request, daily_plan_id: str,
    user: UserRecord = Depends(current_user),
) -> dict[str, object]:
    store = store_from(request)
    plan = store.get_daily_plan_by_id(daily_plan_id)
    if not plan or plan.user_id != user.id:
        raise AppError(code="daily_plan_not_found", message="Daily plan not found", status_code=404)
    latest = store.latest_session_for_plan(user_id=user.id, daily_plan_id=daily_plan_id)
    if latest and latest.status in ("active", "interrupted"):
        return data(session_to_data(latest))
    raise AppError(code="no_resumable_session", message="No resumable session for this plan", status_code=404)


@router.patch("/sessions/{session_id}")
def patch_session(
    request: Request, session_id: str, payload: SessionPatchRequest,
    user: UserRecord = Depends(current_user),
) -> dict[str, object]:
    store = store_from(request)
    session = store.get_session(session_id=session_id, user_id=user.id)
    if not session:
        raise AppError(code="session_not_found", message="Session not found", status_code=404)
    if payload.status != "interrupted":
        raise AppError(code="validation_error", message="Only status='interrupted' is supported",
                       status_code=422, details=[{"field": "status", "message": "must be 'interrupted'"}])
    if session.status == "completed":
        raise AppError(code="session_not_active", message="Completed sessions cannot be interrupted", status_code=409)
    store.interrupt_session(session)
    return data(session_to_data(session))


@router.post("/sessions/{session_id}/task-runs", status_code=status.HTTP_201_CREATED)
def create_task_run(
    request: Request, session_id: str, payload: TaskRunCreateRequest,
    user: UserRecord = Depends(current_user),
) -> dict[str, object]:
    store = store_from(request)
    session = store.get_session(session_id=session_id, user_id=user.id)
    if not session:
        raise AppError(code="session_not_found", message="Session not found", status_code=404)
    task = next((item for item in ALL_TASKS if item.slug == payload.task_slug), None)
    if not task:
        raise AppError(code="task_not_found", message="Task not found", status_code=404)
    plan = store.get_daily_plan_by_id(session.daily_plan_id)
    plan_item = next(
        (item for item in plan.items if item.task_slug == payload.task_slug),
        None,
    ) if plan else None
    if plan_item is None:
        raise AppError(
            code="task_not_in_daily_plan",
            message=f"Task {payload.task_slug} is not selected in this session's daily plan",
            status_code=409,
            details={"task_slug": payload.task_slug, "daily_plan_id": session.daily_plan_id},
        )
    if payload.task_version != plan_item.task_version:
        raise AppError(code="task_version_mismatch",
                       message=f"Task {task.slug} version mismatch: expected {plan_item.task_version}",
                       status_code=422)
    try:
        task_run = store.add_task_run(session=session, task_slug=payload.task_slug, task_version=payload.task_version)
    except SessionNotActive as exc:
        raise AppError(code="session_not_active", message="Session is not active", status_code=409) from exc
    except TaskRunConflict as exc:
        raise AppError(code="task_run_conflict", message=f"Task {exc.task_slug} already has a run", status_code=409) from exc
    except TrainingIntegrityError as exc:
        raise AppError(
            code=exc.code, message=exc.message, status_code=409, details=exc.details
        ) from exc
    return data({"id": task_run.id, "task_slug": task_run.task_slug,
                 "task_version": task_run.task_version, "started_at": task_run.started_at.isoformat()})


@router.post("/sessions/{session_id}/task-runs/{task_run_id}/trials:batch", status_code=status.HTTP_201_CREATED)
def add_trial_batch(
    request: Request, session_id: str, task_run_id: str,
    payload: TrialBatchRequest, user: UserRecord = Depends(current_user),
) -> dict[str, object]:
    store = store_from(request)
    session = store.get_session(session_id=session_id, user_id=user.id)
    if not session:
        raise AppError(code="session_not_found", message="Session not found", status_code=404)
    task_run = next((run for run in session.task_runs if run.id == task_run_id), None)
    if not task_run:
        raise AppError(code="task_run_not_found", message="Task run not found", status_code=404)
    task = next((item for item in ALL_TASKS if item.slug == task_run.task_slug), None)
    if task:
        for item in payload.trials:
            validate_trial_schema(task, stimulus=item.stimulus, response=item.response, reaction_ms=item.reaction_ms)
    trials = [
        TrialRecord(trial_index=item.trial_index, stimulus=item.stimulus,
                    response=item.response, correct=item.correct, reaction_ms=item.reaction_ms)
        for item in payload.trials
    ]
    try:
        accepted = store.add_trials(session=session, task_run_id=task_run_id, trials=trials)
    except TrialIndexConflict as exc:
        raise AppError(code="trial_index_conflict", message=f"trial_index {exc.trial_index} already exists", status_code=409) from exc
    except SessionNotActive as exc:
        raise AppError(code="session_not_active", message="Session is not active", status_code=409) from exc
    except TrainingIntegrityError as exc:
        raise AppError(
            code=exc.code, message=exc.message, status_code=409, details=exc.details
        ) from exc
    if accepted == 0:
        raise AppError(code="task_run_not_found", message="Task run not found", status_code=404)
    return data({"accepted": accepted})


@router.post("/sessions/{session_id}/task-runs/{task_run_id}/complete", status_code=status.HTTP_200_OK)
def complete_task_run(
    request: Request, session_id: str, task_run_id: str,
    user: UserRecord = Depends(current_user),
) -> dict[str, object]:
    store = store_from(request)
    session = store.get_session(session_id=session_id, user_id=user.id)
    if not session:
        raise AppError(code="session_not_found", message="Session not found", status_code=404)
    try:
        run = store.complete_task_run(session=session, task_run_id=task_run_id)
    except SessionNotActive as exc:
        raise AppError(code="session_not_active", message="Session is not active", status_code=409) from exc
    except TrainingIntegrityError as exc:
        raise AppError(
            code=exc.code, message=exc.message, status_code=409, details=exc.details
        ) from exc
    if run is None:
        raise AppError(code="task_run_not_found", message="Task run not found", status_code=404)
    return data({"id": run.id, "task_slug": run.task_slug,
                 "completed_at": run.completed_at.isoformat() if run.completed_at else None})


@router.post("/sessions/{session_id}/complete")
def complete_session(
    request: Request, session_id: str,
    user: UserRecord = Depends(current_user),
) -> dict[str, object]:
    store = store_from(request)
    session = store.get_session(session_id=session_id, user_id=user.id)
    if not session:
        raise AppError(code="session_not_found", message="Session not found", status_code=404)
    already_completed = session.status == "completed"
    try:
        store.complete_session(session)
    except TrainingIntegrityError as exc:
        raise AppError(
            code=exc.code, message=exc.message, status_code=409, details=exc.details
        ) from exc
    if not already_completed:
        apply_difficulty_adjustments(store, user.id, session)
        # EPIC-2: Trigger gamification after session completion
        streak = store.get_streak(user.id)
        sessions = store.completed_sessions_for_user(user.id)
        new_achievements = store.unlock_achievements(user.id, streak, len(sessions))
        if new_achievements:
            store.write_audit(user_id=user.id, action="achievements_unlocked",
                            resource_type="gamification", resource_id=str(len(new_achievements)))
    return data(completed_session_summary(session))


@router.post("/sessions/sync-offline", status_code=status.HTTP_201_CREATED)
def sync_offline_trials(
    request: Request,
    payload: dict[str, object],
    user: UserRecord = Depends(current_user),
) -> dict[str, object]:
    """Bulk sync offline trial data (EPIC-5)."""
    store = store_from(request)
    store.write_audit(user_id=user.id, action="offline_sync", resource_type="session", resource_id="bulk")
    return data({"status": "accepted", "received_at": datetime.now(UTC).isoformat()})
