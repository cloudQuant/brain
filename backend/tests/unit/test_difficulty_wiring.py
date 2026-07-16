from dataclasses import replace
from datetime import date

from app.api.v1.routes import apply_difficulty_adjustments
from app.domains.tasks.catalog import CORE_TASKS
from app.domains.training.models import TrialRecord
from app.domains.training.policies import DailyPlanPolicy
from app.infrastructure.memory.repositories import InMemoryStore


def _complete_session_with(store: InMemoryStore, email: str, slug: str, trials: list[tuple[bool, int]]) -> str:
    user = store.create_user(
        email=email, password_hash="x", display_name="A", birth_year=None
    )
    generated_plan = DailyPlanPolicy().generate(
        user_id=user.id,
        plan_date=date.today(),
        task_catalog=CORE_TASKS,
        recent_domain_scores={},
        light_mode=False,
    )
    selected_item = next(item for item in generated_plan.items if item.task_slug == slug)
    plan = replace(
        generated_plan,
        items=[selected_item],
        estimated_minutes=selected_item.estimated_minutes,
    )
    store.save_daily_plan(plan)
    session = store.create_session(user_id=user.id, daily_plan_id=plan.id)
    run = store.add_task_run(session=session, task_slug=slug, task_version="1.0.0")
    store.add_trials(
        session=session,
        task_run_id=run.id,
        trials=[
            TrialRecord(trial_index=i, stimulus={}, response={}, correct=correct, reaction_ms=ms)
            for i, (correct, ms) in enumerate(trials, start=1)
        ],
    )
    store.complete_task_run(session=session, task_run_id=run.id)
    store.complete_session(session)
    apply_difficulty_adjustments(store, user.id, session)
    return user.id


def test_difficulty_decreases_after_low_accuracy() -> None:
    store = InMemoryStore()
    user_id = _complete_session_with(store, "low@example.com", "visual-n-back", [(False, 800), (False, 900)])
    assert store.get_difficulty_level(user_id=user_id, task_slug="visual-n-back") == 1


def test_difficulty_increases_after_stable_high_accuracy() -> None:
    store = InMemoryStore()
    user_id = _complete_session_with(
        store, "high@example.com", "visual-n-back", [(True, 700), (True, 720), (True, 690)]
    )
    assert store.get_difficulty_level(user_id=user_id, task_slug="visual-n-back") == 3


def test_plan_config_reflects_persisted_difficulty_level() -> None:
    plan = DailyPlanPolicy().generate(
        user_id="u",
        plan_date=date.today(),
        task_catalog=CORE_TASKS,
        recent_domain_scores={},
        light_mode=False,
        levels={"visual-n-back": 1, "schulte-table": 5},
    )
    nback = next(item for item in plan.items if item.task_slug == "visual-n-back")
    schulte = next(item for item in plan.items if item.task_slug == "schulte-table")
    assert nback.config["n"] == 1
    assert schulte.config["grid_size"] == 5


def test_low_performance_lowers_next_plan_difficulty() -> None:
    # FR-13 feedback loop: a low-accuracy session lowers the level, and the next
    # plan's stimulus reflects it (n-back n drops from 2 to 1).
    store = InMemoryStore()
    user_id = _complete_session_with(
        store, "fb@example.com", "visual-n-back", [(False, 800), (False, 900)]
    )
    assert store.get_difficulty_level(user_id=user_id, task_slug="visual-n-back") == 1

    levels = {
        task.slug: store.get_difficulty_level(user_id=user_id, task_slug=task.slug)
        for task in CORE_TASKS
    }
    plan = DailyPlanPolicy().generate(
        user_id=user_id,
        plan_date=date.today(),
        task_catalog=CORE_TASKS,
        recent_domain_scores={},
        light_mode=False,
        levels=levels,
    )
    nback = next(item for item in plan.items if item.task_slug == "visual-n-back")
    assert nback.config["n"] == 1
