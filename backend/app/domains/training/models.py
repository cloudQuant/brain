from __future__ import annotations

from dataclasses import dataclass, field
from datetime import UTC, date, datetime
from uuid import uuid4


def new_id(prefix: str) -> str:
    return f"{prefix}_{uuid4().hex}"


class TrainingIntegrityError(ValueError):
    """Stable domain error raised when persisted training facts are inconsistent."""

    def __init__(
        self,
        *,
        code: str,
        message: str,
        details: dict[str, object] | None = None,
    ) -> None:
        self.code = code
        self.message = message
        self.details = details or {}
        super().__init__(message)


@dataclass(frozen=True)
class DailyPlanItem:
    id: str
    sequence: int
    task_slug: str
    task_version: str
    domain: str
    estimated_minutes: int
    config: dict[str, object]


@dataclass(frozen=True)
class DailyPlan:
    id: str
    user_id: str
    plan_date: date
    status: str
    estimated_minutes: int
    items: list[DailyPlanItem]
    created_at: datetime = field(default_factory=lambda: datetime.now(UTC))


@dataclass(frozen=True)
class DifficultyDecision:
    next_level: int
    reason_code: str
    explanation: str
    policy_version: str = "difficulty-policy-v1"


@dataclass
class TrialRecord:
    trial_index: int
    stimulus: dict[str, object]
    response: dict[str, object]
    correct: bool
    reaction_ms: int | None = None


@dataclass
class TaskRunRecord:
    id: str
    task_slug: str
    task_version: str
    started_at: datetime
    trials: list[TrialRecord] = field(default_factory=list)
    # FR-6: when set, the task was finished in this session. A completed task is
    # skipped on resume and can never receive a second run (no score grinding).
    completed_at: datetime | None = None


@dataclass
class SessionRecord:
    id: str
    user_id: str
    daily_plan_id: str
    status: str
    started_at: datetime
    completed_at: datetime | None = None
    task_runs: list[TaskRunRecord] = field(default_factory=list)

    def all_trials(self) -> list[TrialRecord]:
        return [trial for run in self.task_runs for trial in run.trials]


def require_task_in_daily_plan(plan: DailyPlan | None, task_slug: str) -> None:
    if plan is not None and any(item.task_slug == task_slug for item in plan.items):
        return
    raise TrainingIntegrityError(
        code="task_not_in_daily_plan",
        message=f"Task {task_slug} is not selected in this session's daily plan",
        details={"task_slug": task_slug},
    )


def validate_session_completion(session: SessionRecord, plan: DailyPlan | None) -> None:
    """Require exactly the selected plan surface to contain completed, non-empty runs."""
    if session.status == "completed":
        return
    if plan is None:
        raise TrainingIntegrityError(
            code="daily_plan_not_found",
            message="Daily plan not found for session",
            details={"daily_plan_id": session.daily_plan_id},
        )

    planned_slugs = {item.task_slug for item in plan.items}
    run_slugs = {run.task_slug for run in session.task_runs}
    unplanned_slugs = sorted(run_slugs - planned_slugs)
    if unplanned_slugs:
        raise TrainingIntegrityError(
            code="session_has_unplanned_task_runs",
            message="Session contains task runs outside its daily plan",
            details={"unplanned_task_slugs": unplanned_slugs},
        )
    if not session.task_runs:
        raise TrainingIntegrityError(
            code="session_has_no_task_runs",
            message="Session has no task runs",
        )

    completed_slugs = {
        run.task_slug
        for run in session.task_runs
        if run.completed_at is not None and bool(run.trials)
    }
    missing_slugs = sorted(planned_slugs - completed_slugs)
    if missing_slugs:
        raise TrainingIntegrityError(
            code="session_plan_incomplete",
            message="Every selected daily-plan task must have a completed task run",
            details={"missing_task_slugs": missing_slugs},
        )
