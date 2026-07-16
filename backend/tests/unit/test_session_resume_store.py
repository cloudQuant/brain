from datetime import UTC, datetime

import mongomock
import pytest
from sqlalchemy import create_engine
from sqlalchemy.pool import StaticPool

from app.domains.training.errors import SessionNotActive, TaskRunConflict
from app.domains.training.models import TaskRunRecord, TrialRecord
from app.infrastructure.memory.repositories import InMemoryStore
from app.infrastructure.mysql.models import Base
from app.infrastructure.mysql.relational import SqlAlchemyRelational
from app.infrastructure.persistent import PersistentStore
from app.infrastructure.telemetry.mongo import MongoTelemetry


def _persistent_store() -> PersistentStore:
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    relational = SqlAlchemyRelational(engine)
    telemetry = MongoTelemetry(mongomock.MongoClient()["braindaily_resume_test"])
    return PersistentStore(relational, telemetry)


@pytest.fixture(params=["memory", "persistent"])
def store(request: pytest.FixtureRequest):
    if request.param == "memory":
        return InMemoryStore()
    return _persistent_store()


def _seed_user(store, email: str = "s@example.com") -> str:
    return store.create_user(
        email=email, password_hash="h", display_name="S", birth_year=1990
    ).id


def _seed_plan(store, user_id: str, plan_id: str = "plan_1"):
    from datetime import date

    from app.domains.training.models import DailyPlan, DailyPlanItem

    store.save_daily_plan(
        DailyPlan(
            id=plan_id,
            user_id=user_id,
            plan_date=date(2026, 7, 10),
            status="ready",
            estimated_minutes=10,
            items=[
                DailyPlanItem(
                    id="item_1",
                    sequence=1,
                    task_slug="visual-n-back",
                    task_version="1.0.0",
                    domain="working_memory",
                    estimated_minutes=2,
                    config={},
                )
            ],
        )
    )


def _trials(n: int) -> list[TrialRecord]:
    return [
        TrialRecord(
            trial_index=i,
            stimulus={"p": i},
            response={"k": "match"},
            correct=True,
            reaction_ms=700,
        )
        for i in range(1, n + 1)
    ]


def _complete_selected_task(store, session, trial_count: int = 1) -> TaskRunRecord:
    run = store.add_task_run(
        session=session, task_slug="visual-n-back", task_version="1.0.0"
    )
    store.add_trials(
        session=session, task_run_id=run.id, trials=_trials(trial_count)
    )
    store.complete_task_run(session=session, task_run_id=run.id)
    return run


def _assert_integrity_error(exc: pytest.ExceptionInfo[ValueError], code: str) -> None:
    assert getattr(exc.value, "code", None) == code


def test_add_task_run_rejects_slug_outside_daily_plan(store) -> None:
    user_id = _seed_user(store)
    _seed_plan(store, user_id)
    session = store.create_session(user_id=user_id, daily_plan_id="plan_1")

    with pytest.raises(ValueError) as exc:
        store.add_task_run(session=session, task_slug="stroop", task_version="1.0.0")

    _assert_integrity_error(exc, "task_not_in_daily_plan")


def test_complete_task_run_rejects_zero_trials(store) -> None:
    user_id = _seed_user(store)
    _seed_plan(store, user_id)
    session = store.create_session(user_id=user_id, daily_plan_id="plan_1")
    run = store.add_task_run(
        session=session, task_slug="visual-n-back", task_version="1.0.0"
    )

    with pytest.raises(ValueError) as exc:
        store.complete_task_run(session=session, task_run_id=run.id)

    _assert_integrity_error(exc, "task_run_has_no_trials")


def test_complete_session_rejects_empty_session(store) -> None:
    user_id = _seed_user(store)
    _seed_plan(store, user_id)
    session = store.create_session(user_id=user_id, daily_plan_id="plan_1")

    with pytest.raises(ValueError) as exc:
        store.complete_session(session)

    _assert_integrity_error(exc, "session_has_no_task_runs")


def test_complete_session_rejects_incomplete_task_run(store) -> None:
    user_id = _seed_user(store)
    _seed_plan(store, user_id)
    session = store.create_session(user_id=user_id, daily_plan_id="plan_1")
    run = store.add_task_run(
        session=session, task_slug="visual-n-back", task_version="1.0.0"
    )
    store.add_trials(session=session, task_run_id=run.id, trials=_trials(1))

    with pytest.raises(ValueError) as exc:
        store.complete_session(session)

    _assert_integrity_error(exc, "session_plan_incomplete")


def test_complete_session_rejects_legacy_unplanned_run(store) -> None:
    user_id = _seed_user(store)
    _seed_plan(store, user_id)
    session = store.create_session(user_id=user_id, daily_plan_id="plan_1")
    now = datetime.now(UTC)
    session.task_runs.append(
        TaskRunRecord(
            id="legacy_off_plan",
            task_slug="stroop",
            task_version="1.0.0",
            started_at=now,
            completed_at=now,
            trials=_trials(1),
        )
    )

    with pytest.raises(ValueError) as exc:
        store.complete_session(session)

    _assert_integrity_error(exc, "session_has_unplanned_task_runs")


def test_latest_session_for_plan_returns_none_when_empty(store) -> None:
    user_id = _seed_user(store)
    _seed_plan(store, user_id)
    assert store.latest_session_for_plan(user_id=user_id, daily_plan_id="plan_1") is None


def test_latest_session_for_plan_returns_session(store) -> None:
    user_id = _seed_user(store)
    _seed_plan(store, user_id)
    session = store.create_session(user_id=user_id, daily_plan_id="plan_1")
    latest = store.latest_session_for_plan(user_id=user_id, daily_plan_id="plan_1")
    assert latest is not None
    assert latest.id == session.id


def test_interrupt_then_resume_round_trip(store) -> None:
    user_id = _seed_user(store)
    _seed_plan(store, user_id)
    session = store.create_session(user_id=user_id, daily_plan_id="plan_1")

    store.interrupt_session(session)
    assert session.status == "interrupted"
    # Reloading from the store (esp. PersistentStore) must persist the status.
    reloaded = store.get_session(session_id=session.id, user_id=user_id)
    assert reloaded is not None
    assert reloaded.status == "interrupted"

    store.resume_session(reloaded)
    assert reloaded.status == "active"
    assert store.get_session(session_id=session.id, user_id=user_id).status == "active"


def test_interrupt_and_resume_are_noops_on_completed(store) -> None:
    user_id = _seed_user(store)
    _seed_plan(store, user_id)
    session = store.create_session(user_id=user_id, daily_plan_id="plan_1")
    _complete_selected_task(store, session)
    store.complete_session(session)
    assert session.status == "completed"

    store.interrupt_session(session)
    store.resume_session(session)
    assert session.status == "completed"  # terminal state preserved


def test_complete_task_run_marks_completed_at_and_persists(store) -> None:
    user_id = _seed_user(store)
    _seed_plan(store, user_id)
    session = store.create_session(user_id=user_id, daily_plan_id="plan_1")
    run = store.add_task_run(session=session, task_slug="visual-n-back", task_version="1.0.0")
    store.add_trials(session=session, task_run_id=run.id, trials=_trials(1))

    finished = store.complete_task_run(session=session, task_run_id=run.id)
    assert finished is not None
    assert finished.completed_at is not None

    reloaded = store.get_session(session_id=session.id, user_id=user_id)
    assert reloaded.task_runs[0].completed_at is not None


def test_complete_task_run_is_idempotent(store) -> None:
    user_id = _seed_user(store)
    _seed_plan(store, user_id)
    session = store.create_session(user_id=user_id, daily_plan_id="plan_1")
    run = store.add_task_run(session=session, task_slug="visual-n-back", task_version="1.0.0")
    store.add_trials(session=session, task_run_id=run.id, trials=_trials(1))

    first = store.complete_task_run(session=session, task_run_id=run.id)
    second = store.complete_task_run(session=session, task_run_id=run.id)
    assert first.completed_at == second.completed_at


def test_complete_task_run_missing_returns_none(store) -> None:
    user_id = _seed_user(store)
    _seed_plan(store, user_id)
    session = store.create_session(user_id=user_id, daily_plan_id="plan_1")
    assert store.complete_task_run(session=session, task_run_id="bogus") is None


def test_complete_task_run_requires_active_session(store) -> None:
    user_id = _seed_user(store)
    _seed_plan(store, user_id)
    session = store.create_session(user_id=user_id, daily_plan_id="plan_1")
    run = store.add_task_run(session=session, task_slug="visual-n-back", task_version="1.0.0")
    store.add_trials(session=session, task_run_id=run.id, trials=_trials(1))
    store.complete_task_run(session=session, task_run_id=run.id)
    store.complete_session(session)
    with pytest.raises(SessionNotActive):
        store.complete_task_run(session=session, task_run_id=run.id)


def test_add_task_run_rejects_duplicate_slug(store) -> None:
    user_id = _seed_user(store)
    _seed_plan(store, user_id)
    session = store.create_session(user_id=user_id, daily_plan_id="plan_1")
    store.add_task_run(session=session, task_slug="visual-n-back", task_version="1.0.0")
    with pytest.raises(TaskRunConflict):
        store.add_task_run(session=session, task_slug="visual-n-back", task_version="1.0.0")


def test_add_task_run_requires_active_session(store) -> None:
    user_id = _seed_user(store)
    _seed_plan(store, user_id)
    session = store.create_session(user_id=user_id, daily_plan_id="plan_1")
    store.interrupt_session(session)
    with pytest.raises(SessionNotActive):
        store.add_task_run(session=session, task_slug="visual-n-back", task_version="1.0.0")


def test_trial_level_resume_appends_to_existing_run(store) -> None:
    user_id = _seed_user(store)
    _seed_plan(store, user_id)
    session = store.create_session(user_id=user_id, daily_plan_id="plan_1")
    run = store.add_task_run(session=session, task_slug="visual-n-back", task_version="1.0.0")
    store.add_trials(session=session, task_run_id=run.id, trials=_trials(2))

    store.interrupt_session(session)
    store.resume_session(session)

    accepted = store.add_trials(session=session, task_run_id=run.id, trials=_trials_range(3, 4))
    assert accepted == 2
    reloaded = store.get_session(session_id=session.id, user_id=user_id)
    assert len(reloaded.task_runs[0].trials) == 4


def _trials_range(start: int, end: int) -> list[TrialRecord]:
    return [
        TrialRecord(
            trial_index=i,
            stimulus={"p": i},
            response={"k": "match"},
            correct=True,
            reaction_ms=710,
        )
        for i in range(start, end + 1)
    ]


def test_latest_session_picks_most_recent_by_started_at_in_memory() -> None:
    store = InMemoryStore()
    user_id = _seed_user(store)
    _seed_plan(store, user_id)
    older = store.create_session(user_id=user_id, daily_plan_id="plan_1")
    newer = store.create_session(user_id=user_id, daily_plan_id="plan_1")
    # Force deterministic ordering (create_session stamps near-identical times).
    older.started_at = datetime(2026, 7, 10, 9, tzinfo=UTC)
    newer.started_at = datetime(2026, 7, 10, 10, tzinfo=UTC)

    latest = store.latest_session_for_plan(user_id=user_id, daily_plan_id="plan_1")
    assert latest is not None
    assert latest.id == newer.id


def test_sessions_for_user_includes_active_interrupted_and_completed(store) -> None:
    user_id = _seed_user(store, email="all-statuses@example.com")
    _seed_plan(store, user_id)
    active = store.create_session(user_id=user_id, daily_plan_id="plan_1")
    interrupted = store.create_session(user_id=user_id, daily_plan_id="plan_1")
    store.interrupt_session(interrupted)
    completed = store.create_session(user_id=user_id, daily_plan_id="plan_1")
    _complete_selected_task(store, completed)
    store.complete_session(completed)

    sessions = store.sessions_for_user(user_id)

    assert {session.id for session in sessions} == {active.id, interrupted.id, completed.id}
