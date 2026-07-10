from __future__ import annotations

from datetime import UTC, date, datetime

from fastapi import APIRouter, Depends, Header, Request, Response, status
from pydantic import BaseModel, EmailStr, Field

from app.core.config import get_settings
from app.core.errors import AppError
from app.core.security import create_access_token, decode_access_token, hash_password, verify_password
from app.domains.tasks.catalog import CORE_TASKS, TaskMetadata
from app.domains.tasks.validation import validate_trial_schema
from app.domains.training.errors import SessionNotActive, TaskVersionMismatch, TrialIndexConflict
from app.domains.training.models import DailyPlan, SessionRecord, TrialRecord
from app.domains.training.policies import DailyPlanPolicy, DifficultyPolicy
from app.domains.training.scoring import (
    consecutive_low_scores_for_task,
    domain_trend_rows,
    recent_domain_scores,
    run_accuracy,
    run_median_reaction_ms,
)
from app.domains.training.store import Store
from app.domains.users.models import UserRecord


router = APIRouter()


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


class DeleteAccountRequest(BaseModel):
    confirm: str


class ConsentGrantRequest(BaseModel):
    viewer_email: EmailStr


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
        raise AppError(
            code="not_authenticated",
            message="Authentication required",
            status_code=401,
        )
    token = authorization.removeprefix("Bearer ").strip()
    user_id = decode_access_token(token, get_settings())
    user = store_from(request).get_user(user_id)
    if not user:
        raise AppError(
            code="not_authenticated",
            message="Authentication required",
            status_code=401,
        )
    return user


def task_to_data(task: TaskMetadata) -> dict[str, object]:
    return {
        "slug": task.slug,
        "name": task.name,
        "version": task.version,
        "domain": task.domain,
        "status": task.status,
        "default_minutes": task.default_minutes,
        "input_modes": list(task.input_modes),
        "accessibility": task.accessibility,
        "scoring_version": task.scoring_version,
        "telemetry_schema": task.telemetry_schema,
        "description": task.description,
    }


def plan_to_data(plan: DailyPlan) -> dict[str, object]:
    return {
        "id": plan.id,
        "user_id": plan.user_id,
        "plan_date": plan.plan_date.isoformat(),
        "status": plan.status,
        "estimated_minutes": plan.estimated_minutes,
        "items": [
            {
                "id": item.id,
                "sequence": item.sequence,
                "task_slug": item.task_slug,
                "task_version": item.task_version,
                "domain": item.domain,
                "estimated_minutes": item.estimated_minutes,
                "config": item.config,
            }
            for item in plan.items
        ],
    }


def user_to_data(user: UserRecord) -> dict[str, object]:
    return {
        "id": user.id,
        "email": user.email,
        "display_name": user.display_name,
        "birth_year": user.birth_year,
        "preferences": user.preferences,
        "status": user.status,
        "created_at": user.created_at.isoformat(),
    }


def session_to_data(session: SessionRecord) -> dict[str, object]:
    return {
        "id": session.id,
        "daily_plan_id": session.daily_plan_id,
        "status": session.status,
        "started_at": session.started_at.isoformat(),
        "completed_at": session.completed_at.isoformat() if session.completed_at else None,
        "task_runs": [
            {
                "id": run.id,
                "task_slug": run.task_slug,
                "task_version": run.task_version,
                "started_at": run.started_at.isoformat(),
                "trial_count": len(run.trials),
            }
            for run in session.task_runs
        ],
    }


def completed_session_summary(session: SessionRecord) -> dict[str, object]:
    trials = session.all_trials()
    correct = sum(1 for trial in trials if trial.correct)
    accuracy = round(correct / len(trials), 4) if trials else 0.0
    return {
        **session_to_data(session),
        "trial_count": len(trials),
        "accuracy": accuracy,
    }


def apply_difficulty_adjustments(store: Store, user_id: str, session: SessionRecord) -> None:
    """Run the DifficultyPolicy per task and persist the next level (FR-13)."""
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
            user_id=user_id,
            task_slug=run.task_slug,
            level=decision.next_level,
            policy_version=decision.policy_version,
        )


@router.get("/health")
def health() -> dict[str, object]:
    return data(
        {
            "service": "braindaily-api",
            "status": "ok",
            "checked_at": datetime.now(UTC).isoformat(),
        }
    )


@router.post("/auth/register", status_code=status.HTTP_201_CREATED)
def register(
    request: Request,
    payload: RegisterRequest,
    _rate_limit: None = Depends(auth_rate_limit),
) -> dict[str, object]:
    try:
        user = store_from(request).create_user(
            email=payload.email,
            password_hash=hash_password(payload.password),
            display_name=payload.display_name,
            birth_year=payload.birth_year,
        )
    except ValueError as exc:
        raise AppError(
            code="email_taken",
            message="Email is already registered",
            status_code=409,
        ) from exc

    token = create_access_token(user_id=user.id, settings=get_settings())
    return data({"user": user_to_data(user), "access_token": token, "token_type": "bearer"})


@router.post("/auth/login")
def login(
    request: Request,
    payload: LoginRequest,
    _rate_limit: None = Depends(auth_rate_limit),
) -> dict[str, object]:
    user = store_from(request).get_user_by_email(payload.email)
    if not user or not verify_password(payload.password, user.password_hash):
        raise AppError(
            code="invalid_credentials",
            message="Email or password is incorrect",
            status_code=401,
        )
    token = create_access_token(user_id=user.id, settings=get_settings())
    return data({"user": user_to_data(user), "access_token": token, "token_type": "bearer"})


@router.post("/auth/refresh")
def refresh(request: Request, authorization: str | None = Header(default=None)) -> dict[str, object]:
    user = current_user(request, authorization)
    token = create_access_token(user_id=user.id, settings=get_settings())
    return data({"access_token": token, "token_type": "bearer"})


@router.get("/me")
def me(user: UserRecord = Depends(current_user)) -> dict[str, object]:
    return data(user_to_data(user))


@router.post("/baseline-assessments", status_code=status.HTTP_201_CREATED)
def create_baseline_assessment(
    payload: BaselineAssessmentRequest,
    user: UserRecord = Depends(current_user),
) -> dict[str, object]:
    return data(
        {
            "id": f"baseline_{user.id}",
            "user_id": user.id,
            "status": "recorded",
            "domains": payload.domains,
            "disclaimer": "这不是医疗诊断，仅用于个性化起始难度。",
        }
    )


@router.get("/tasks")
def list_tasks(user: UserRecord = Depends(current_user)) -> dict[str, object]:
    _ = user
    return data([task_to_data(task) for task in CORE_TASKS])


@router.get("/daily-plans/today")
def today_plan(request: Request, user: UserRecord = Depends(current_user)) -> dict[str, object]:
    store = store_from(request)
    today = date.today()
    plan = store.get_daily_plan(user_id=user.id, plan_date=today)
    if not plan:
        history = store.completed_sessions_for_user(user.id)
        scores = recent_domain_scores(history, CORE_TASKS)
        light_mode = bool(user.preferences.get("light_mode", False))
        levels = {
            task.slug: store.get_difficulty_level(user_id=user.id, task_slug=task.slug)
            for task in CORE_TASKS
        }
        plan = DailyPlanPolicy().generate(
            user_id=user.id,
            plan_date=today,
            task_catalog=CORE_TASKS,
            recent_domain_scores=scores,
            light_mode=light_mode,
            levels=levels,
        )
        store.save_daily_plan(plan)
    return data(plan_to_data(plan))


@router.post("/sessions", status_code=status.HTTP_201_CREATED)
def create_session(
    request: Request,
    payload: SessionCreateRequest,
    user: UserRecord = Depends(current_user),
) -> dict[str, object]:
    store = store_from(request)
    plan = store.get_daily_plan_by_id(payload.daily_plan_id)
    if not plan or plan.user_id != user.id:
        raise AppError(
            code="daily_plan_not_found",
            message="Daily plan not found",
            status_code=404,
        )
    session = store.create_session(user_id=user.id, daily_plan_id=payload.daily_plan_id)
    return data(session_to_data(session))


@router.post("/sessions/{session_id}/task-runs", status_code=status.HTTP_201_CREATED)
def create_task_run(
    request: Request,
    session_id: str,
    payload: TaskRunCreateRequest,
    user: UserRecord = Depends(current_user),
) -> dict[str, object]:
    store = store_from(request)
    session = store.get_session(session_id=session_id, user_id=user.id)
    if not session:
        raise AppError(code="session_not_found", message="Session not found", status_code=404)
    task = next((item for item in CORE_TASKS if item.slug == payload.task_slug), None)
    if not task:
        raise AppError(code="task_not_found", message="Task not found", status_code=404)
    if payload.task_version != task.version:
        raise AppError(
            code="task_version_mismatch",
            message=f"Task {task.slug} version mismatch: expected {task.version}",
            status_code=422,
        )
    try:
        task_run = store.add_task_run(
            session=session,
            task_slug=payload.task_slug,
            task_version=payload.task_version,
        )
    except SessionNotActive as exc:
        raise AppError(
            code="session_not_active",
            message="Session is not active and cannot accept new task runs",
            status_code=409,
        ) from exc
    return data(
        {
            "id": task_run.id,
            "task_slug": task_run.task_slug,
            "task_version": task_run.task_version,
            "started_at": task_run.started_at.isoformat(),
        }
    )


@router.post(
    "/sessions/{session_id}/task-runs/{task_run_id}/trials:batch",
    status_code=status.HTTP_201_CREATED,
)
def add_trial_batch(
    request: Request,
    session_id: str,
    task_run_id: str,
    payload: TrialBatchRequest,
    user: UserRecord = Depends(current_user),
) -> dict[str, object]:
    store = store_from(request)
    session = store.get_session(session_id=session_id, user_id=user.id)
    if not session:
        raise AppError(code="session_not_found", message="Session not found", status_code=404)
    task_run = next((run for run in session.task_runs if run.id == task_run_id), None)
    if not task_run:
        raise AppError(code="task_run_not_found", message="Task run not found", status_code=404)
    task = next((item for item in CORE_TASKS if item.slug == task_run.task_slug), None)
    if task:
        for item in payload.trials:
            validate_trial_schema(
                task,
                stimulus=item.stimulus,
                response=item.response,
                reaction_ms=item.reaction_ms,
            )
    trials = [
        TrialRecord(
            trial_index=item.trial_index,
            stimulus=item.stimulus,
            response=item.response,
            correct=item.correct,
            reaction_ms=item.reaction_ms,
        )
        for item in payload.trials
    ]
    try:
        accepted = store.add_trials(session=session, task_run_id=task_run_id, trials=trials)
    except TrialIndexConflict as exc:
        raise AppError(
            code="trial_index_conflict",
            message=f"trial_index {exc.trial_index} already exists for this task run",
            status_code=409,
        ) from exc
    except SessionNotActive as exc:
        raise AppError(
            code="session_not_active",
            message="Session is not active and cannot accept new trials",
            status_code=409,
        ) from exc
    if accepted == 0:
        raise AppError(code="task_run_not_found", message="Task run not found", status_code=404)
    return data({"accepted": accepted})


@router.post("/sessions/{session_id}/complete")
def complete_session(
    request: Request,
    session_id: str,
    user: UserRecord = Depends(current_user),
) -> dict[str, object]:
    store = store_from(request)
    session = store.get_session(session_id=session_id, user_id=user.id)
    if not session:
        raise AppError(code="session_not_found", message="Session not found", status_code=404)
    already_completed = session.status == "completed"
    store.complete_session(session)
    if not already_completed:
        apply_difficulty_adjustments(store, user.id, session)
    return data(completed_session_summary(session))


@router.get("/progress/summary")
def progress_summary(request: Request, user: UserRecord = Depends(current_user)) -> dict[str, object]:
    store = store_from(request)
    sessions = store.completed_sessions_for_user(user.id)
    trials = [trial for session in sessions for trial in session.all_trials()]
    correct = sum(1 for trial in trials if trial.correct)
    accuracy = round(correct / len(trials), 4) if trials else None
    score = 50 if accuracy is None else round(50 + (accuracy * 30) + min(len(sessions), 20), 1)
    return data(
        {
            "user_id": user.id,
            "completed_sessions": len(sessions),
            "trial_count": len(trials),
            "overall_accuracy": accuracy,
            "domains": domain_trend_rows(sessions, CORE_TASKS),
            "brain_health_lite": {
                "score": score,
                "trend": "insufficient_data" if len(sessions) < 3 else "stable",
                "disclaimer": "仅用于个人趋势跟踪，不用于诊断、治疗或疾病风险判断。",
            },
        }
    )


@router.post("/data/export")
def export_data(request: Request, user: UserRecord = Depends(current_user)) -> dict[str, object]:
    store = store_from(request)
    export = store.create_export(user.id)
    store.write_audit(
        user_id=user.id, action="export_data", resource_type="user", resource_id=user.id
    )
    return data(export)


@router.delete("/me", status_code=status.HTTP_204_NO_CONTENT)
def delete_account(
    request: Request,
    payload: DeleteAccountRequest,
    user: UserRecord = Depends(current_user),
) -> Response:
    if payload.confirm != "DELETE":
        raise AppError(
            code="validation_error",
            message="Confirmation must be the string 'DELETE'",
            status_code=422,
            details=[{"field": "confirm", "message": "must equal 'DELETE'"}],
        )
    store = store_from(request)
    store.write_audit(
        user_id=user.id, action="delete_account", resource_type="user", resource_id=user.id
    )
    store.delete_user(user.id)
    return Response(status_code=204)


@router.post("/consent-grants", status_code=status.HTTP_201_CREATED)
def grant_consent(
    request: Request,
    payload: ConsentGrantRequest,
    user: UserRecord = Depends(current_user),
) -> dict[str, object]:
    store = store_from(request)
    viewer = store.get_user_by_email(payload.viewer_email)
    if not viewer:
        raise AppError(code="viewer_not_found", message="Viewer account not found", status_code=404)
    grant_id = store.grant_consent(user_id=user.id, viewer_user_id=viewer.id)
    store.write_audit(
        user_id=user.id, action="grant_consent", resource_type="consent_grant", resource_id=viewer.id
    )
    return data({"grant_id": grant_id, "viewer_user_id": viewer.id})


@router.delete("/consent-grants/{viewer_user_id}", status_code=status.HTTP_204_NO_CONTENT)
def revoke_consent(
    request: Request,
    viewer_user_id: str,
    user: UserRecord = Depends(current_user),
) -> Response:
    store = store_from(request)
    store.revoke_consent(user_id=user.id, viewer_user_id=viewer_user_id)
    store.write_audit(
        user_id=user.id, action="revoke_consent", resource_type="consent_grant", resource_id=viewer_user_id
    )
    return Response(status_code=204)


@router.get("/consent-grants")
def list_outgoing_grants(
    request: Request,
    user: UserRecord = Depends(current_user),
) -> dict[str, object]:
    return data(store_from(request).list_outgoing_grants(user.id))


@router.get("/consent-grants/incoming")
def list_incoming_grants(
    request: Request,
    user: UserRecord = Depends(current_user),
) -> dict[str, object]:
    return data(store_from(request).list_incoming_grants(user.id))


@router.get("/family/summary/{user_id}")
def family_summary(
    request: Request,
    user_id: str,
    user: UserRecord = Depends(current_user),
) -> dict[str, object]:
    store = store_from(request)
    # The authenticated viewer must hold an active consent grant from the target.
    if not store.has_consent(user_id=user_id, viewer_user_id=user.id):
        raise AppError(
            code="forbidden",
            message="You are not authorized to view this summary",
            status_code=403,
        )
    return data(store.family_monthly_summary(user_id))
