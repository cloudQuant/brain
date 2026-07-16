from __future__ import annotations

from collections import defaultdict
from datetime import UTC, timedelta, timezone
from statistics import median as _median
from zoneinfo import ZoneInfo

from app.domains.tasks.catalog import TaskMetadata
from app.domains.training.models import SessionRecord, TaskRunRecord, TrialRecord
from app.domains.users.models import UserRecord


def calendar_days_for_month(
    sessions: list[SessionRecord],
    *,
    month: str,
    utc_offset_minutes: int = 0,
    timezone_name: str | None = None,
) -> list[dict[str, object]]:
    """Group completed task runs by the user's local calendar date.

    A completed task remains calendar activity if its session is active or
    interrupted. Naive legacy timestamps are interpreted as UTC. An IANA
    timezone takes precedence over the fixed-offset compatibility fallback.
    """
    local_timezone = (
        ZoneInfo(timezone_name)
        if timezone_name is not None
        else timezone(timedelta(minutes=utc_offset_minutes))
    )
    slugs_by_date: dict[str, set[str]] = defaultdict(set)
    for session in sessions:
        for run in session.task_runs:
            if run.completed_at is None:
                continue
            completed_at = run.completed_at
            if completed_at.tzinfo is None or completed_at.utcoffset() is None:
                completed_at = completed_at.replace(tzinfo=UTC)
            local_date = completed_at.astimezone(local_timezone).date()
            if local_date.strftime("%Y-%m") == month:
                slugs_by_date[local_date.isoformat()].add(run.task_slug)

    return [
        {
            "date": day,
            "completed_task_slugs": sorted(slugs),
            "completed_count": len(slugs),
        }
        for day, slugs in sorted(slugs_by_date.items())
    ]


def _aggregate_domain_stats(
    sessions: list[SessionRecord],
    catalog: tuple[TaskMetadata, ...],
    *,
    completed_runs_only: bool = False,
) -> tuple[dict[str, int], dict[str, int]]:
    """Shared helper: compute correct_by_domain and total_by_domain."""
    correct_by_domain: dict[str, int] = defaultdict(int)
    total_by_domain: dict[str, int] = defaultdict(int)
    for session in sessions:
        for run in session.task_runs:
            if completed_runs_only and run.completed_at is None:
                continue
            domain = domain_for_slug(run.task_slug, catalog)
            if not domain:
                continue
            for trial in run.trials:
                total_by_domain[domain] += 1
                if trial.correct:
                    correct_by_domain[domain] += 1
    return correct_by_domain, total_by_domain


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
    correct_by_domain, total_by_domain = _aggregate_domain_stats(sessions, catalog)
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


def accuracy_of(trials: list[TrialRecord]) -> float:
    if not trials:
        return 0.0
    return round(sum(1 for trial in trials if trial.correct) / len(trials), 4)


def build_export(user: UserRecord | None, sessions: list[SessionRecord]) -> dict[str, object]:
    """Assemble a user's portable data export (FR-21). No medical conclusions."""
    return {
        "user": {"email": user.email if user else None, "display_name": user.display_name if user else None},
        "completed_sessions": len(sessions),
        "sessions": [
            {
                "id": session.id,
                "started_at": session.started_at.isoformat(),
                "completed_at": session.completed_at.isoformat() if session.completed_at else None,
                "task_runs": [
                    {
                        "task_slug": run.task_slug, "trial_count": len(run.trials),
                        "accuracy": accuracy_of(run.trials),
                    } for run in session.task_runs
                ],
            } for session in sessions
        ],
        "disclaimer": "仅用于个人趋势跟踪，不用于诊断、治疗或疾病风险判断。",
    }


def build_family_summary(user_id: str, sessions: list[SessionRecord]) -> dict[str, object]:
    """Non-medical monthly aggregate for a family viewer (FR-19, NFR-11)."""
    trials = [trial for session in sessions for trial in session.all_trials()]
    correct = sum(1 for trial in trials if trial.correct)
    accuracy = round(correct / len(trials), 4) if trials else None
    return {
        "user_id": user_id, "completed_sessions": len(sessions),
        "total_trials": len(trials), "overall_accuracy": accuracy,
        "trend": "insufficient_data" if len(sessions) < 3 else "stable",
        "disclaimer": "仅显示坚持情况与个人趋势，不提供疾病风险或临床结论。",
    }


def domain_trend_rows(
    sessions: list[SessionRecord],
    catalog: tuple[TaskMetadata, ...],
) -> list[dict[str, object]]:
    """Per-domain accuracy + trial count for the progress dashboard (FR-17)."""
    correct_by_domain, total_by_domain = _aggregate_domain_stats(
        sessions, catalog, completed_runs_only=True
    )
    rows: list[dict[str, object]] = []
    for domain in dict.fromkeys(task.domain for task in catalog):
        total = total_by_domain.get(domain, 0)
        correct = correct_by_domain.get(domain, 0)
        rows.append({
            "domain": domain, "trial_count": total,
            "accuracy": round(correct / total, 4) if total else None,
            "status": "insufficient_data" if total < 5 else "stable",
        })
    return rows


def task_result_rows(
    sessions: list[SessionRecord],
    catalog: tuple[TaskMetadata, ...],
    *,
    limit: int = 100,
) -> list[dict[str, object]]:
    """Compact per-task score history for a user's personal progress view."""
    tasks_by_slug = {task.slug: task for task in catalog}
    rows_with_time: list[tuple[object, dict[str, object]]] = []
    for session in sessions:
        for run in session.task_runs:
            if run.completed_at is None:
                continue
            task = tasks_by_slug.get(run.task_slug)
            if not task:
                continue
            trial_count = len(run.trials)
            correct_count = sum(1 for trial in run.trials if trial.correct)
            completed_at = run.completed_at
            rows_with_time.append((completed_at, {
                "task_slug": run.task_slug, "task_name": task.name, "domain": task.domain,
                "trial_count": trial_count, "correct_count": correct_count,
                "accuracy": round(correct_count / trial_count, 4) if trial_count else None,
                "median_reaction_ms": run_median_reaction_ms(run),
                "completed_at": completed_at.isoformat(),
            }))
    rows_with_time.sort(key=lambda item: item[0], reverse=True)
    return [row for _, row in rows_with_time[:limit]]


def compute_radar_chart_data(
    sessions: list[SessionRecord],
    catalog: tuple[TaskMetadata, ...],
) -> list[dict[str, object]]:
    """Generate radar chart data: avg score per domain over last 30 sessions."""
    domain_scores: dict[str, list[float]] = defaultdict(list)

    for session in sessions[-30:]:
        for run in session.task_runs:
            domain = domain_for_slug(run.task_slug, catalog)
            if not domain:
                continue
            acc = sum(1 for t in run.trials if t.correct) / len(run.trials) if run.trials else 0
            domain_scores[domain].append(acc)

    result = []
    for domain in dict.fromkeys(task.domain for task in catalog):
        scores = domain_scores.get(domain, [])
        avg = round(sum(scores) / len(scores), 4) if scores else None
        result.append({
            "domain": domain, "domain_name": domain,
            "avg_accuracy": avg, "sample_size": len(scores),
            "status": "sufficient" if scores else "insufficient_data",
        })
    return result


def compute_trend_analysis(
    sessions: list[SessionRecord],
    catalog: tuple[TaskMetadata, ...],
) -> dict[str, object]:
    """Trend analysis: weekly/monthly improvement or decline."""
    if len(sessions) < 2:
        return {
            "weekly_trend": "insufficient_data", "monthly_trend": "insufficient_data",
            "best_domain": None, "weakest_domain": None,
            "disclaimer": "数据不足，无法分析趋势。",
        }

    ordered = sorted(sessions, key=lambda s: s.started_at)
    mid = len(ordered) // 2
    first_half = ordered[:mid]
    second_half = ordered[mid:]

    def avg_accuracy(sessions_list: list[SessionRecord]) -> float:
        total = sum(len(s.all_trials()) for s in sessions_list)
        correct = sum(sum(1 for t in s.all_trials() if t.correct) for s in sessions_list)
        return correct / total if total > 0 else 0

    first_acc = avg_accuracy(first_half)
    second_acc = avg_accuracy(second_half)
    diff = second_acc - first_acc

    weekly_trend = "improving" if diff > 0.05 else ("declining" if diff < -0.05 else "stable")

    domain_accs: dict[str, list[float]] = defaultdict(list)
    for session in ordered:
        for run in session.task_runs:
            domain = domain_for_slug(run.task_slug, catalog)
            if not domain:
                continue
            acc = sum(1 for t in run.trials if t.correct) / len(run.trials) if run.trials else 0
            domain_accs[domain].append(acc)

    domain_avgs = {d: sum(accs) / len(accs) for d, accs in domain_accs.items()}
    best_domain = max(domain_avgs, key=domain_avgs.get) if domain_avgs else None
    weakest_domain = min(domain_avgs, key=domain_avgs.get) if domain_avgs else None

    return {
        "weekly_trend": weekly_trend, "monthly_trend": weekly_trend,
        "best_domain": best_domain, "weakest_domain": weakest_domain,
        "first_half_accuracy": round(first_acc, 4),
        "second_half_accuracy": round(second_acc, 4),
        "change": round(diff, 4),
        "disclaimer": "趋势分析仅供参考，不构成医学诊断。",
    }
