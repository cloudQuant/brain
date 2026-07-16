"""Shared helpers, Pydantic models, dependencies, and service singletons
extracted from the original monolithic routes.py.

All domain route modules import from here to avoid duplication.
"""
from __future__ import annotations

from datetime import date, datetime, timezone
from hashlib import sha256

from fastapi import Header, Request, status
from pydantic import BaseModel, EmailStr, Field

from app.core.config import get_settings
from app.core.errors import AppError
from app.core.security import (
    create_access_token,
    create_refresh_token,
    decode_access_token,
    decode_refresh_token,
    hash_password,
    verify_password,
)
from app.domains.baseline.models import BaselineTaskResult
from app.domains.experiments.framework import (
    DEFAULT_FLAGS,
    ExperimentService,
    FeatureFlagService,
)
from app.domains.tasks.catalog import ALL_TASKS, CORE_TASKS, TaskMetadata
from app.domains.training.models import DailyPlan, SessionRecord, TrialRecord
from app.domains.training.policies import DifficultyPolicy
from app.domains.training.scoring import (
    consecutive_low_scores_for_task,
    run_accuracy,
    run_median_reaction_ms,
)
from app.domains.training.store import Store
from app.domains.users.models import UserRecord
from app.domains.users.roles import (
    ParentChildManager,
    RoleManager,
    UserMode,
    UserRole,
    ModeManager,
)

# ---------------------------------------------------------------------------
# Pydantic request models
# ---------------------------------------------------------------------------


class RegisterRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8)
    display_name: str = ""
    birth_year: int | None = Field(default=None, ge=1900, le=date.today().year)


class LoginRequest(BaseModel):
    email: EmailStr
    password: str


class SessionCreateRequest(BaseModel):
    daily_plan_id: str


class DailyPlanSelectionRequest(BaseModel):
    selected_task_slugs: list[str] = Field(min_length=1)


class SessionPatchRequest(BaseModel):
    status: str


class TaskRunCreateRequest(BaseModel):
    task_slug: str
    task_version: str


class TrialIn(BaseModel):
    trial_index: int = Field(ge=1)
    stimulus: dict[str, object]
    response: dict[str, object]
    correct: bool
    reaction_ms: int | None = Field(default=None, ge=0, le=30_000)


class TrialBatchRequest(BaseModel):
    trials: list[TrialIn] = Field(min_length=1, max_length=500)


class BaselineAssessmentRequest(BaseModel):
    domains: list[str] = Field(default_factory=list)
    self_report: dict[str, object] = Field(default_factory=dict)


class BaselineResultsRequest(BaseModel):
    results: list[dict[str, object]]
    self_report: dict[str, object] = Field(default_factory=dict)


class DeleteAccountRequest(BaseModel):
    confirm: str


class ConsentGrantRequest(BaseModel):
    viewer_email: EmailStr


class ReminderPreferenceRequest(BaseModel):
    enabled: bool = False
    preferred_time: str = "09:00"
    timezone: str = "UTC"
    days_of_week: list[int] = Field(default_factory=lambda: [1, 2, 3, 4, 5, 6, 7])
    message_template: str = "该训练大脑啦！💪"
    sound_enabled: bool = True


class MoodEntryRequest(BaseModel):
    mood_score: int = Field(ge=1, le=5, default=3)
    energy_level: int = Field(ge=1, le=5, default=3)
    stress_level: int = Field(ge=1, le=5, default=3)
    sleep_hours: float | None = None
    sleep_quality: int | None = Field(default=None, ge=1, le=5)
    tags: list[str] = Field(default_factory=list)
    note: str | None = None


# ---------------------------------------------------------------------------
# Helper functions
# ---------------------------------------------------------------------------


def data(payload: object, status_code: int = 200) -> dict[str, object]:
    return {"data": payload}


def store_from(request: Request) -> Store:
    return request.app.state.store


def auth_rate_limit(request: Request) -> None:
    limiter = request.app.state.auth_limiter
    key = request.client.host if request.client else "unknown"
    if not limiter.allow(key):
        raise AppError(
            code="rate_limited",
            message="Too many auth attempts, please try again later.",
            status_code=429,
        )


def current_user(
    request: Request,
    authorization: str | None = Header(default=None),
) -> UserRecord:
    if not authorization or not authorization.startswith("Bearer "):
        raise AppError(code="not_authenticated", message="Authentication required", status_code=401)
    token = authorization.removeprefix("Bearer ").strip()
    user_id = decode_access_token(token, get_settings())
    user = store_from(request).get_user(user_id)
    if not user:
        raise AppError(code="not_authenticated", message="Authentication required", status_code=401)
    return user


def task_to_data(task: TaskMetadata) -> dict[str, object]:
    return {
        "slug": task.slug, "name": task.name, "version": task.version,
        "domain": task.domain, "status": task.status,
        "default_minutes": task.default_minutes, "default_difficulty": task.default_difficulty,
        "input_modes": list(task.input_modes),
        "accessibility": task.accessibility, "scoring_version": task.scoring_version,
        "telemetry_schema": task.telemetry_schema, "description": task.description,
    }


def plan_to_data(plan: DailyPlan) -> dict[str, object]:
    return {
        "id": plan.id, "user_id": plan.user_id,
        "plan_date": plan.plan_date.isoformat(), "status": plan.status,
        "estimated_minutes": plan.estimated_minutes,
        "items": [
            {
                "id": item.id, "sequence": item.sequence,
                "task_slug": item.task_slug, "task_version": item.task_version,
                "domain": item.domain, "estimated_minutes": item.estimated_minutes,
                "config": item.config,
            } for item in plan.items
        ],
    }


def user_to_data(user: UserRecord) -> dict[str, object]:
    return {
        "id": user.id, "email": user.email, "display_name": user.display_name,
        "birth_year": user.birth_year, "preferences": user.preferences,
        "status": user.status, "created_at": user.created_at.isoformat(),
    }


def session_to_data(session: SessionRecord) -> dict[str, object]:
    return {
        "id": session.id, "daily_plan_id": session.daily_plan_id,
        "status": session.status,
        "started_at": session.started_at.isoformat(),
        "completed_at": session.completed_at.isoformat() if session.completed_at else None,
        "task_runs": [
            {
                "id": run.id, "task_slug": run.task_slug,
                "task_version": run.task_version,
                "started_at": run.started_at.isoformat(),
                "completed_at": run.completed_at.isoformat() if run.completed_at else None,
                "trial_count": len(run.trials),
            } for run in session.task_runs
        ],
    }


def completed_session_summary(session: SessionRecord) -> dict[str, object]:
    trials = session.all_trials()
    correct = sum(1 for trial in trials if trial.correct)
    accuracy = round(correct / len(trials), 4) if trials else 0.0
    return {**session_to_data(session), "trial_count": len(trials), "accuracy": accuracy}


def apply_difficulty_adjustments(store: Store, user_id: str, session: SessionRecord) -> None:
    policy = DifficultyPolicy()
    history = store.completed_sessions_for_user(user_id)
    for run in session.task_runs:
        current_level = store.get_difficulty_level(user_id=user_id, task_slug=run.task_slug)
        decision = policy.adjust(
            current_level=current_level,
            recent_accuracy=run_accuracy(run),
            median_reaction_ms=run_median_reaction_ms(run) or 0,
            completion_rate=1.0,
            consecutive_low_scores=consecutive_low_scores_for_task(history, run.task_slug),
        )
        store.save_difficulty_snapshot(
            user_id=user_id, task_slug=run.task_slug,
            level=decision.next_level, policy_version=decision.policy_version,
        )


# ---------------------------------------------------------------------------
# Service singletons (experiment framework, roles, modes, parent-child)
# ---------------------------------------------------------------------------

_feature_flag_service = FeatureFlagService()
_experiment_service = ExperimentService()
_role_manager = RoleManager()
_mode_manager = ModeManager(_role_manager)
_parent_child_manager = ParentChildManager()

for flag in DEFAULT_FLAGS:
    _feature_flag_service.register_flag(flag)

_experiment_service.register_experiment(
    "baseline_flow",
    {"control": 0.5, "treatment": 0.5},
)
