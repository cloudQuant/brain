from datetime import date, timedelta

from app.domains.tasks.catalog import ALL_TASKS
from app.domains.training.policies import DailyPlanPolicy


def build_plan(*, plan_date: date, light_mode: bool = False):
    return DailyPlanPolicy().generate(
        user_id="user_1",
        plan_date=plan_date,
        task_catalog=ALL_TASKS,
        recent_domain_scores={},
        light_mode=light_mode,
    )


def test_catalog_has_fourteen_registered_tasks() -> None:
    assert len(ALL_TASKS) == 14


def test_standard_plan_rotates_deterministically_with_item_total_minutes() -> None:
    plan_date = date(2026, 7, 16)

    first = build_plan(plan_date=plan_date)
    second = build_plan(plan_date=plan_date)

    assert [item.task_slug for item in first.items] == [item.task_slug for item in second.items]
    assert 3 <= len(first.items) <= 4
    assert first.estimated_minutes == sum(item.estimated_minutes for item in first.items)
    assert 10 <= first.estimated_minutes <= 15
    assert all(item.config["plan_policy_version"] == "daily-rotation-v1" for item in first.items)


def test_standard_rotation_covers_every_catalog_task_in_fourteen_days() -> None:
    start = date(1970, 1, 1)
    plans = [build_plan(plan_date=start + timedelta(days=offset)) for offset in range(14)]

    recommended = {
        item.task_slug
        for plan in plans
        for item in plan.items
    }

    assert recommended == {task.slug for task in ALL_TASKS}
    assert all(3 <= len(plan.items) <= 4 for plan in plans)
    assert all(10 <= plan.estimated_minutes <= 15 for plan in plans)


def test_light_plan_uses_fewer_tasks_and_is_shorter_than_standard() -> None:
    plan_date = date(2026, 7, 16)

    standard = build_plan(plan_date=plan_date)
    light = build_plan(plan_date=plan_date, light_mode=True)

    assert len(light.items) == 3
    assert light.estimated_minutes == sum(item.estimated_minutes for item in light.items)
    assert 6 <= light.estimated_minutes <= 10
    assert light.estimated_minutes < standard.estimated_minutes


def test_light_stroop_uses_twelve_trials() -> None:
    light = build_plan(plan_date=date(1970, 1, 1), light_mode=True)

    stroop = next(item for item in light.items if item.task_slug == "stroop")

    assert stroop.config["trials"] == 12


def test_explicitly_excluding_experimental_tasks_uses_only_stable_candidates() -> None:
    plan = DailyPlanPolicy().generate(
        user_id="user_1",
        plan_date=date(1970, 1, 6),
        task_catalog=ALL_TASKS,
        recent_domain_scores={},
        light_mode=False,
        include_experimental=False,
    )
    catalog_by_slug = {task.slug: task for task in ALL_TASKS}

    assert plan.items
    assert all(catalog_by_slug[item.task_slug].status == "stable" for item in plan.items)


def test_selected_task_slugs_match_catalog_defaults_and_order() -> None:
    plan = DailyPlanPolicy().generate(
        user_id="user_1",
        plan_date=date(2026, 7, 16),
        task_catalog=ALL_TASKS,
        recent_domain_scores={},
        light_mode=False,
        levels={task.slug: task.default_difficulty for task in ALL_TASKS},
        selected_task_slugs=["decision-making", "delayed-recall"],
    )

    assert [item.task_slug for item in plan.items] == ["delayed-recall", "decision-making"]
    assert plan.estimated_minutes == 7
    assert plan.estimated_minutes == sum(item.estimated_minutes for item in plan.items)
    assert plan.items[0].config["items"] == 6
    assert plan.items[1].config["trials"] == 6
    assert plan.items[1].config["time_limit_sec"] == 20
    assert all(item.config["plan_policy_version"] == "daily-rotation-v1" for item in plan.items)
