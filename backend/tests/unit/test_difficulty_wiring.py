from app.api.v1.routes import apply_difficulty_adjustments
from app.infrastructure.memory.repositories import InMemoryStore
from app.domains.training.models import TrialRecord


def _complete_session_with(store: InMemoryStore, email: str, slug: str, trials: list[tuple[bool, int]]) -> str:
    user = store.create_user(
        email=email, password_hash="x", display_name="A", birth_year=None
    )
    session = store.create_session(user_id=user.id, daily_plan_id="plan_1")
    run = store.add_task_run(session=session, task_slug=slug, task_version="1.0.0")
    store.add_trials(
        session=session,
        task_run_id=run.id,
        trials=[
            TrialRecord(trial_index=i, stimulus={}, response={}, correct=correct, reaction_ms=ms)
            for i, (correct, ms) in enumerate(trials, start=1)
        ],
    )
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
