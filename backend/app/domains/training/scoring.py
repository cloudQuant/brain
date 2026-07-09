from __future__ import annotations

from collections import defaultdict
from statistics import median as _median

from app.domains.tasks.catalog import TaskMetadata
from app.domains.training.models import SessionRecord, TaskRunRecord, TrialRecord


def domain_for_slug(task_slug: str, catalog: tuple[TaskMetadata, ...]) -> str | None:
    for task in catalog:
        if task.slug == task_slug:
            return task.domain
    return None


def run_accuracy(run: TaskRunRecord) -> float:
    if not run.trials:
        return 0.0
    correct = sum(1 for trial in run.trials if trial.correct)
    return correct / len(run.trials)


def run_median_reaction_ms(run: TaskRunRecord) -> int | None:
    times = [trial.reaction_ms for trial in run.trials if trial.reaction_ms is not None]
    if not times:
        return None
    return int(_median(times))


def _sessions_ordered(sessions: list[SessionRecord]) -> list[SessionRecord]:
    return sorted(sessions, key=lambda session: session.started_at)


def recent_domain_scores(
    sessions: list[SessionRecord],
    catalog: tuple[TaskMetadata, ...],
) -> dict[str, float]:
    """Per-domain accuracy across completed sessions (feeds DailyPlanPolicy)."""
    correct_by_domain: dict[str, int] = defaultdict(int)
    total_by_domain: dict[str, int] = defaultdict(int)
    for session in sessions:
        for run in session.task_runs:
            domain = domain_for_slug(run.task_slug, catalog)
            if not domain:
                continue
            for trial in run.trials:
                total_by_domain[domain] += 1
                if trial.correct:
                    correct_by_domain[domain] += 1
    return {
        domain: round(correct_by_domain[domain] / total, 4)
        for domain, total in total_by_domain.items()
        if total > 0
    }


def consecutive_low_scores_for_task(
    sessions: list[SessionRecord],
    task_slug: str,
    *,
    threshold: float = 0.6,
) -> int:
    """Consecutive most-recent sessions where this task's accuracy was low."""
    ordered = _sessions_ordered(sessions)
    count = 0
    for session in reversed(ordered):
        run = next((r for r in session.task_runs if r.task_slug == task_slug), None)
        if run is None:
            continue
        if run_accuracy(run) < threshold:
            count += 1
        else:
            break
    return count


def domain_trend_rows(
    sessions: list[SessionRecord],
    catalog: tuple[TaskMetadata, ...],
) -> list[dict[str, object]]:
    """Per-domain accuracy + trial count for the progress dashboard (FR-17)."""
    correct_by_domain: dict[str, int] = defaultdict(int)
    total_by_domain: dict[str, int] = defaultdict(int)
    for session in sessions:
        for run in session.task_runs:
            domain = domain_for_slug(run.task_slug, catalog)
            if not domain:
                continue
            for trial in run.trials:
                total_by_domain[domain] += 1
                if trial.correct:
                    correct_by_domain[domain] += 1
    rows: list[dict[str, object]] = []
    for task in catalog:
        domain = task.domain
        total = total_by_domain.get(domain, 0)
        correct = correct_by_domain.get(domain, 0)
        rows.append(
            {
                "domain": domain,
                "trial_count": total,
                "accuracy": round(correct / total, 4) if total else None,
                "status": "insufficient_data" if total < 5 else "stable",
            }
        )
    return rows
