from __future__ import annotations

from dataclasses import dataclass, field
from datetime import timezone, datetime


def new_id(prefix: str) -> str:
    return f"{prefix}_{{{__import__('uuid').uuid4().hex}}}"


@dataclass(frozen=True)
class BaselineTaskResult:
    task_slug: str
    accuracy: float
    median_reaction_ms: int | None
    total_trials: int
    completed: bool


@dataclass(frozen=True)
class BaselineProfile:
    id: str
    user_id: str
    assessed_at: datetime
    domain_scores: dict[str, float]
    baseline_status: str  # "complete" | "partial" | "expired"
    recommended_level: dict[str, int]
    self_report: dict[str, object] = field(default_factory=dict)
    disclaimer: str = "这不是医疗诊断，仅用于个性化起始难度。"
