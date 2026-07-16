from datetime import date

from app.domains.tasks.catalog import CORE_TASKS, validate_task_metadata
from app.domains.training.policies import DailyPlanPolicy, DifficultyPolicy


def test_core_task_catalog_covers_required_domains() -> None:
    validation = validate_task_metadata(CORE_TASKS)

    assert validation.is_valid is True
    assert validation.errors == []
    assert {task.domain for task in CORE_TASKS} >= {
        "working_memory",
        "attention_control",
        "processing_speed",
        "delayed_recall",
    }
    assert {task.slug for task in CORE_TASKS} >= {
        "visual-n-back",
        "stroop",
        "schulte-table",
        "visual-search",
        "delayed-recall",
    }


def test_daily_plan_policy_generates_a_short_ordered_standard_plan() -> None:
    plan = DailyPlanPolicy().generate(
        user_id="user-1",
        plan_date=date(2026, 7, 1),
        task_catalog=CORE_TASKS,
        recent_domain_scores={},
        light_mode=False,
    )

    assert 3 <= len(plan.items) <= 4
    assert plan.estimated_minutes == sum(item.estimated_minutes for item in plan.items)
    assert len({item.domain for item in plan.items}) >= 2
    assert [item.sequence for item in plan.items] == list(range(1, len(plan.items) + 1))


def test_daily_plan_policy_reduces_load_in_light_mode() -> None:
    normal = DailyPlanPolicy().generate(
        user_id="user-1",
        plan_date=date(2026, 7, 1),
        task_catalog=CORE_TASKS,
        recent_domain_scores={},
        light_mode=False,
    )
    light = DailyPlanPolicy().generate(
        user_id="user-1",
        plan_date=date(2026, 7, 1),
        task_catalog=CORE_TASKS,
        recent_domain_scores={},
        light_mode=True,
    )

    assert 2 <= len(light.items) <= 3
    assert light.estimated_minutes == sum(item.estimated_minutes for item in light.items)
    assert light.estimated_minutes < normal.estimated_minutes


def test_difficulty_policy_protects_against_repeated_failure() -> None:
    decision = DifficultyPolicy().adjust(
        current_level=2,
        recent_accuracy=0.52,
        median_reaction_ms=1700,
        completion_rate=0.6,
        consecutive_low_scores=2,
    )

    assert decision.next_level == 1
    assert decision.reason_code == "low_frustration_guardrail"
    assert "降低" in decision.explanation


def test_difficulty_policy_increases_only_when_performance_is_stable() -> None:
    decision = DifficultyPolicy().adjust(
        current_level=1,
        recent_accuracy=0.91,
        median_reaction_ms=720,
        completion_rate=1.0,
        consecutive_low_scores=0,
    )

    assert decision.next_level == 2
    assert decision.reason_code == "stable_high_accuracy"
