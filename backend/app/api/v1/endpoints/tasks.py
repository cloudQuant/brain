"""Task catalog and daily-plan endpoints."""
from __future__ import annotations

from datetime import date
from dataclasses import replace

from fastapi import APIRouter, Depends, Request

from app.api.v1._shared import (
    ALL_TASKS,
    CORE_TASKS,
    DailyPlanSelectionRequest,
    current_user,
    data,
    plan_to_data,
    store_from,
    task_to_data,
)
from app.core.errors import AppError
from app.domains.ai_training.policy import (
    AdaptiveTrainingPolicy,
    compute_fatigue_index,
    identify_weak_domains,
)
from app.domains.training.policies import DAILY_PLAN_POLICY_VERSION, DailyPlanPolicy
from app.domains.training.scoring import recent_domain_scores
from app.domains.users.models import UserRecord

router = APIRouter()


def _uses_current_daily_plan_policy(plan) -> bool:
    return bool(plan.items) and all(
        item.config.get("plan_policy_version") == DAILY_PLAN_POLICY_VERSION
        for item in plan.items
    )


def _generate_today_plan(
    *, request: Request, user: UserRecord, plan_date: date,
    selected_task_slugs: list[str] | None = None,
):
    store = store_from(request)
    history = store.completed_sessions_for_user(user.id)
    scores = recent_domain_scores(history, ALL_TASKS)
    light_mode = bool(user.preferences.get("light_mode", False))
    user_difficulty = int(user.preferences.get("difficulty_level", 2))
    levels = {
        task.slug: store.get_difficulty_level(
            user_id=user.id, task_slug=task.slug, default=task.default_difficulty,
        )
        for task in ALL_TASKS
    }
    return DailyPlanPolicy().generate(
        user_id=user.id,
        plan_date=plan_date,
        task_catalog=ALL_TASKS,
        recent_domain_scores=scores,
        light_mode=light_mode,
        levels=levels,
        include_experimental=True,
        user_difficulty=user_difficulty,
        selected_task_slugs=selected_task_slugs,
    )


@router.get("/tasks")
def list_tasks(user: UserRecord = Depends(current_user)) -> dict[str, object]:
    _ = user
    return data([task_to_data(task) for task in ALL_TASKS])


@router.get("/daily-plans/today")
def today_plan(request: Request, user: UserRecord = Depends(current_user)) -> dict[str, object]:
    store = store_from(request)
    today = date.today()
    plan = store.get_daily_plan(user_id=user.id, plan_date=today)

    if plan and not _uses_current_daily_plan_policy(plan):
        existing_session = store.latest_session_for_plan(
            user_id=user.id, daily_plan_id=plan.id,
        )
        if existing_session:
            return data(plan_to_data(plan))

    if not plan or not _uses_current_daily_plan_policy(plan):
        regenerated = _generate_today_plan(request=request, user=user, plan_date=today)
        plan = replace(regenerated, id=plan.id, created_at=plan.created_at) if plan else regenerated
        store.save_daily_plan(plan)
    return data(plan_to_data(plan))


@router.put("/daily-plans/today")
def replace_today_plan_selection(
    request: Request,
    payload: DailyPlanSelectionRequest,
    user: UserRecord = Depends(current_user),
) -> dict[str, object]:
    selected_slugs = payload.selected_task_slugs
    known_slugs = {task.slug for task in ALL_TASKS}
    if len(selected_slugs) != len(set(selected_slugs)):
        raise AppError(
            code="validation_error", message="selected_task_slugs must not contain duplicates", status_code=422,
        )
    unknown_slugs = sorted(set(selected_slugs) - known_slugs)
    if unknown_slugs:
        raise AppError(
            code="validation_error", message="selected_task_slugs contains unknown tasks", status_code=422,
            details=[{"field": "selected_task_slugs", "message": ", ".join(unknown_slugs)}],
        )

    store = store_from(request)
    today = date.today()
    existing = store.get_daily_plan(user_id=user.id, plan_date=today)
    if existing:
        latest_session = store.latest_session_for_plan(user_id=user.id, daily_plan_id=existing.id)
        if latest_session and latest_session.status in {"active", "interrupted", "completed"}:
            raise AppError(
                code="daily_plan_already_started", message="A started daily plan cannot be replaced", status_code=409,
            )

    plan = _generate_today_plan(
        request=request, user=user, plan_date=today, selected_task_slugs=selected_slugs,
    )
    if existing:
        plan = replace(plan, id=existing.id, created_at=existing.created_at)
    store.save_daily_plan(plan)
    return data(plan_to_data(plan))


@router.get("/daily-plans/personalized")
def personalized_plan(request: Request, user: UserRecord = Depends(current_user)) -> dict[str, object]:
    """Generate an AI-adaptive daily plan based on weak domains and fatigue."""
    store = store_from(request)
    today = date.today()

    # Get recent sessions for fatigue analysis
    history = store.completed_sessions_for_user(user.id)
    light_mode = bool(user.preferences.get("light_mode", False))

    # Compute fatigue
    fatigue = compute_fatigue_index(history)

    # Identify weak domains
    levels = {
        task.slug: store.get_difficulty_level(
            user_id=user.id, task_slug=task.slug, default=task.default_difficulty,
        )
        for task in CORE_TASKS
    }
    weak_domains = identify_weak_domains(history, CORE_TASKS, top_n=2)

    # Generate adaptive plan
    policy = AdaptiveTrainingPolicy()
    plan = policy.generate(
        user_id=user.id,
        plan_date=today,
        catalog=CORE_TASKS,
        completed_sessions=history,
        fatigue=fatigue,
        weak_domains=weak_domains,
        preferences={"light_mode": light_mode},
        levels=levels,
    )

    store.save_daily_plan(plan)
    return data(plan_to_data(plan))
