"""Adaptive AI training plan policy (EPIC-8).

Uses a rule-based engine that considers:
1. Weakest cognitive domains → prioritized in plan
2. Fatigue index based on recent training frequency & performance decay
3. Avoids consecutive same-domain tasks
4. Respects user preferences for training intensity
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta

from app.domains.tasks.catalog import TaskMetadata
from app.domains.training.models import DailyPlan, SessionRecord

# ---------------------------------------------------------------------------
# Fatigue computation
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class FatigueProfile:
    """Computed fatigue state for a user."""

    index: float  # 0.0 (fully recovered) - 1.0 (highly fatigued)
    sessions_last_7d: int
    avg_accuracy_7d: float | None
    consecutive_days: int
    decay_factor: float  # performance decay multiplier


def compute_fatigue_index(
    sessions: list[SessionRecord],
    days_back: int = 7,
    *,
    as_of: date | None = None,
) -> FatigueProfile:
    """
    Compute user fatigue profile from recent sessions.

    Factors:
    - Session frequency in the past N days (more sessions → higher fatigue)
    - Recent accuracy trend (declining accuracy → higher fatigue)
    - Consecutive training days
    """
    if days_back < 1:
        raise ValueError("days_back must be at least 1")

    reference_date = as_of or utc_now().date()
    cutoff = reference_date - timedelta(days=days_back - 1)

    recent = [
        s for s in sessions
        if s.started_at.date() >= cutoff and s.status == "completed"
    ]

    if not recent:
        return FatigueProfile(
            index=0.0,
            sessions_last_7d=0,
            avg_accuracy_7d=None,
            consecutive_days=0,
            decay_factor=1.0,
        )

    sessions_last_7d = len(recent)

    # Compute average accuracy
    accuracies: list[float] = []
    for s in recent:
        trials = s.all_trials()
        if trials:
            acc = sum(1 for t in trials if t.correct) / len(trials)
            accuracies.append(acc)

    avg_accuracy = sum(accuracies) / len(accuracies) if accuracies else None

    # Consecutive training days
    dates = sorted(set(s.started_at.date() for s in recent), reverse=True)
    consecutive_days = 1
    if len(dates) >= 2:
        for i in range(1, len(dates)):
            if dates[i - 1] - dates[i] == timedelta(days=1):
                consecutive_days += 1
            else:
                break

    # Fatigue formula: weighted combination
    # Frequency factor: 0-0.4 based on sessions per week
    freq_factor = min(sessions_last_7d / 14, 1.0) * 0.4

    # Accuracy decay factor: 0-0.3
    # If accuracy < 0.7, add penalty
    accuracy_penalty = 0.0
    if avg_accuracy is not None and avg_accuracy < 0.7:
        accuracy_penalty = (0.7 - avg_accuracy) / 0.7 * 0.3

    # Consecutive days factor: 0-0.3
    consec_factor = min(consecutive_days / 10, 1.0) * 0.3

    fatigue_index = min(freq_factor + accuracy_penalty + consec_factor, 1.0)

    # Decay factor: how much to scale down recommended volume
    decay_factor = max(1.0 - fatigue_index * 0.5, 0.5)

    return FatigueProfile(
        index=fatigue_index,
        sessions_last_7d=sessions_last_7d,
        avg_accuracy_7d=round(avg_accuracy, 4) if avg_accuracy is not None else None,
        consecutive_days=consecutive_days,
        decay_factor=round(decay_factor, 4),
    )


# ---------------------------------------------------------------------------
# Domain weakness detection
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class DomainWeakness:
    """Identified weak cognitive domain."""

    domain: str
    avg_accuracy: float | None
    session_count: int
    priority: int  # 1 = weakest


def identify_weak_domains(
    sessions: list[SessionRecord],
    catalog: tuple[TaskMetadata, ...],
    top_n: int = 2,
) -> list[DomainWeakness]:
    """
    Identify the N weakest cognitive domains based on recent accuracy.
    """
    domain_stats: dict[str, dict] = {}

    for s in sessions:
        if s.status != "completed":
            continue
        for run in s.task_runs:
            task_meta = next((t for t in catalog if t.slug == run.task_slug), None)
            if not task_meta:
                continue
            domain = task_meta.domain
            if domain not in domain_stats:
                domain_stats[domain] = {"accuracies": [], "count": 0}
            trials = run.trials
            if trials:
                acc = sum(1 for t in trials if t.correct) / len(trials)
                domain_stats[domain]["accuracies"].append(acc)
            domain_stats[domain]["count"] += 1

    weaknesses: list[DomainWeakness] = []
    for domain, stats in domain_stats.items():
        avg_acc = (
            sum(stats["accuracies"]) / len(stats["accuracies"])
            if stats["accuracies"]
            else None
        )
        weaknesses.append(DomainWeakness(
            domain=domain,
            avg_accuracy=round(avg_acc, 4) if avg_acc is not None else None,
            session_count=stats["count"],
            priority=0,
        ))

    # Sort by accuracy ascending (weakest first)
    weaknesses.sort(key=lambda w: w.avg_accuracy if w.avg_accuracy is not None else 1.0)

    # Assign priorities by recreating with new priority
    result: list[DomainWeakness] = []
    for i, w in enumerate(weaknesses[:top_n]):
        result.append(
            DomainWeakness(
                domain=w.domain,
                avg_accuracy=w.avg_accuracy,
                session_count=w.session_count,
                priority=i + 1,
            )
        )
    # Append remaining without priority
    for w in weaknesses[top_n:]:
        result.append(
            DomainWeakness(
                domain=w.domain,
                avg_accuracy=w.avg_accuracy,
                session_count=w.session_count,
                priority=0,
            )
        )
    return result


# ---------------------------------------------------------------------------
# Adaptive Training Policy
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class AdaptiveTrainingPolicy:
    """Rule-based adaptive training plan generator."""

    max_plan_minutes: int = 20
    min_plan_minutes: int = 8
    max_tasks_per_plan: int = 5
    min_tasks_per_plan: int = 2

    def generate(
        self,
        user_id: str,
        plan_date: date,
        catalog: tuple[TaskMetadata, ...],
        completed_sessions: list[SessionRecord],
        fatigue: FatigueProfile,
        weak_domains: list[DomainWeakness],
        preferences: dict[str, object] | None = None,
        levels: dict[str, int] | None = None,
    ) -> DailyPlan:
        """
        Generate an adaptive daily training plan.

        Strategy:
        1. Prioritize weak domains
        2. Scale volume by fatigue decay factor
        3. Avoid consecutive same-domain tasks
        4. Respect light_mode preference
        """
        prefs = preferences or {}
        light_mode = bool(prefs.get("light_mode", False))

        # Determine target minutes based on fatigue and mode
        base_minutes = self.min_plan_minutes if light_mode else self.max_plan_minutes
        target_minutes = max(
            self.min_plan_minutes,
            int(base_minutes * fatigue.decay_factor),
        )

        # Select tasks prioritizing weak domains
        available_tasks = [t for t in catalog if t.status == "stable"]

        # Build ordered task list: weak domain tasks first
        selected_tasks: list[TaskMetadata] = []
        for wd in weak_domains:
            matching = [t for t in available_tasks if t.domain == wd.domain]
            for t in matching:
                if (
                    len(selected_tasks) < self.max_tasks_per_plan
                    and (not selected_tasks or selected_tasks[-1].domain != t.domain)
                ):
                    selected_tasks.append(t)

        # Fill remaining slots with diverse tasks
        for task in available_tasks:
            if len(selected_tasks) >= self.max_tasks_per_plan:
                break
            if task not in selected_tasks and (
                not selected_tasks or selected_tasks[-1].domain != task.domain
            ):
                selected_tasks.append(task)

        # Cap to reasonable number
        num_tasks = min(
            len(selected_tasks),
            self.max_tasks_per_plan if not light_mode else self.min_tasks_per_plan,
        )
        selected_tasks = selected_tasks[:num_tasks]

        # Build plan items using proper dataclass instances
        @dataclass(frozen=True)
        class PlanItem:
            id: str
            sequence: int
            task_slug: str
            task_version: str
            domain: str
            estimated_minutes: int
            config: dict

        items = []
        total_minutes = 0
        for idx, task in enumerate(selected_tasks):
            task_minutes = max(3, int(target_minutes / num_tasks))
            level = (levels or {}).get(task.slug, 2)
            items.append(PlanItem(
                id=f"{user_id}-{plan_date.isoformat()}-task-{idx}",
                sequence=idx + 1,
                task_slug=task.slug,
                task_version=task.version,
                domain=task.domain,
                estimated_minutes=task_minutes,
                config={"difficulty_level": level},
            ))
            total_minutes += task_minutes

        return DailyPlan(
            id=f"{user_id}-{plan_date.isoformat()}",
            user_id=user_id,
            plan_date=plan_date,
            status="ready",
            estimated_minutes=total_minutes,
            items=items,
        )


def utc_now() -> datetime:
    """Return current UTC datetime."""
    return datetime.now(UTC)
