"""Tests for AI adaptive training policy (EPIC-8)."""

from __future__ import annotations

from datetime import UTC, date, datetime, timedelta

from app.domains.ai_training.policy import (
    AdaptiveTrainingPolicy,
    compute_fatigue_index,
    identify_weak_domains,
)
from app.domains.tasks.catalog import CORE_TASKS
from app.domains.training.models import SessionRecord, TaskRunRecord, TrialRecord


def _make_session(
    started_at: datetime,
    task_slugs: list[str],
    accuracies: list[float],
    status: str = "completed",
) -> SessionRecord:
    """Helper to create a session with given task accuracies."""
    task_runs: list[TaskRunRecord] = []
    for slug, acc in zip(task_slugs, accuracies, strict=True):
        trials = [
            TrialRecord(
                trial_index=i + 1,
                stimulus={},
                response={},
                correct=(acc >= 0.5),
                reaction_ms=500,
            )
            for i in range(10)
        ]
        task_runs.append(
            TaskRunRecord(
                id=f"run-{slug}-{started_at.isoformat()}",
                task_slug=slug,
                task_version="1.0.0",
                started_at=started_at,
                completed_at=started_at + timedelta(minutes=3),
                trials=trials,
            )
        )
    return SessionRecord(
        id=f"session-{started_at.isoformat()}",
        user_id="test-user",
        daily_plan_id="plan-test",
        started_at=started_at,
        completed_at=started_at + timedelta(minutes=15),
        status=status,
        task_runs=task_runs,
    )


def test_compute_fatigue_index_no_sessions() -> None:
    """Zero sessions → zero fatigue."""
    profile = compute_fatigue_index([])
    assert profile.index == 0.0
    assert profile.sessions_last_7d == 0
    assert profile.consecutive_days == 0
    assert profile.decay_factor == 1.0


def test_compute_fatigue_index_many_sessions() -> None:
    """Many recent sessions → elevated fatigue."""
    now = datetime(2026, 7, 13, tzinfo=UTC)
    sessions = [
        _make_session(now - timedelta(days=d), ["stroop"], [0.8])
        for d in range(7)
    ]
    profile = compute_fatigue_index(sessions, as_of=now.date())
    assert profile.sessions_last_7d == 7
    assert profile.index > 0.0  # Some fatigue from frequency


def test_compute_fatigue_index_low_accuracy() -> None:
    """Low accuracy increases fatigue."""
    now = datetime(2026, 7, 13, tzinfo=UTC)
    sessions = [
        _make_session(now - timedelta(days=1), ["stroop"], [0.4]),
        _make_session(now, ["stroop"], [0.3]),
    ]
    profile = compute_fatigue_index(sessions, as_of=now.date())
    assert profile.avg_accuracy_7d is not None
    assert profile.avg_accuracy_7d < 0.5


def test_compute_fatigue_index_uses_exact_injected_window() -> None:
    """A seven-day window includes today plus six prior calendar days."""
    as_of = date(2030, 1, 10)
    sessions = [
        _make_session(
            datetime.combine(as_of - timedelta(days=days_ago), datetime.min.time(), UTC),
            ["stroop"],
            [0.8],
        )
        for days_ago in (0, 6, 7)
    ]

    profile = compute_fatigue_index(sessions, days_back=7, as_of=as_of)

    assert profile.sessions_last_7d == 2


def test_identify_weak_domains() -> None:
    """Weakest domains are identified correctly."""
    now = datetime(2026, 7, 13, tzinfo=UTC)
    # Create sessions: working_memory has low accuracy, attention_control has high
    sessions = [
        _make_session(now, ["visual-n-back"], [0.3]),  # working_memory
        _make_session(now, ["visual-n-back"], [0.4]),
        _make_session(now, ["stroop"], [0.9]),  # attention_control
        _make_session(now, ["stroop"], [0.85]),
    ]
    weak = identify_weak_domains(sessions, CORE_TASKS, top_n=2)
    assert len(weak) == 2
    # working_memory should be first (lowest accuracy)
    assert weak[0].domain == "working_memory"
    assert weak[0].priority == 1


def test_adaptive_policy_prioritizes_weak_domains() -> None:
    """AI policy puts weak domain tasks first."""
    now = datetime(2026, 7, 13, tzinfo=UTC)
    sessions = [
        _make_session(now, ["visual-n-back"], [0.3]),
        _make_session(now, ["stroop"], [0.9]),
    ]
    fatigue = compute_fatigue_index(sessions, as_of=now.date())
    weak = identify_weak_domains(sessions, CORE_TASKS, top_n=2)

    policy = AdaptiveTrainingPolicy()
    plan = policy.generate(
        user_id="test-user",
        plan_date=date.today(),
        catalog=CORE_TASKS,
        completed_sessions=sessions,
        fatigue=fatigue,
        weak_domains=weak,
        preferences={"light_mode": False},
    )

    assert len(plan.items) > 0
    # First task should be from a weak domain
    first_task_slug = plan.items[0].task_slug
    first_task = next((t for t in CORE_TASKS if t.slug == first_task_slug), None)
    assert first_task is not None
    assert first_task.domain in [w.domain for w in weak]


def test_adaptive_policy_respects_light_mode() -> None:
    """Light mode produces fewer tasks."""
    policy = AdaptiveTrainingPolicy()
    plan_normal = policy.generate(
        user_id="test-user",
        plan_date=date.today(),
        catalog=CORE_TASKS,
        completed_sessions=[],
        fatigue=compute_fatigue_index([]),
        weak_domains=[],
        preferences={"light_mode": False},
    )
    plan_light = policy.generate(
        user_id="test-user",
        plan_date=date.today(),
        catalog=CORE_TASKS,
        completed_sessions=[],
        fatigue=compute_fatigue_index([]),
        weak_domains=[],
        preferences={"light_mode": True},
    )
    assert len(plan_light.items) <= len(plan_normal.items)


def test_adaptive_policy_avoids_consecutive_same_domain() -> None:
    """Plan should not have consecutive tasks from the same domain."""
    policy = AdaptiveTrainingPolicy()
    plan = policy.generate(
        user_id="test-user",
        plan_date=date.today(),
        catalog=CORE_TASKS,
        completed_sessions=[],
        fatigue=compute_fatigue_index([]),
        weak_domains=[],
        preferences={"light_mode": False},
    )
    for i in range(1, len(plan.items)):
        prev_domain = next(
            (t.domain for t in CORE_TASKS if t.slug == plan.items[i - 1].task_slug),
            None,
        )
        curr_domain = next(
            (t.domain for t in CORE_TASKS if t.slug == plan.items[i].task_slug),
            None,
        )
        assert prev_domain != curr_domain or i == len(plan.items) - 1
