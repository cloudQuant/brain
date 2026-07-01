from __future__ import annotations

from dataclasses import dataclass, field
from datetime import UTC, date, datetime
from uuid import uuid4


def new_id(prefix: str) -> str:
    return f"{prefix}_{uuid4().hex}"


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
