from datetime import date

import mongomock
import pytest
from sqlalchemy import create_engine
from sqlalchemy.pool import StaticPool

from app.domains.tasks.catalog import CORE_TASKS
from app.domains.training.errors import SessionNotActive
from app.domains.training.models import TrialRecord
from app.domains.training.policies import DailyPlanPolicy
from app.infrastructure.mysql.models import Base
from app.infrastructure.mysql.relational import SqlAlchemyRelational
from app.infrastructure.persistent import PersistentStore
from app.infrastructure.telemetry.mongo import MongoTelemetry


@pytest.fixture
def store() -> PersistentStore:
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    relational = SqlAlchemyRelational(engine)
    client = mongomock.MongoClient()
    telemetry = MongoTelemetry(client["braindaily_test"])
    return PersistentStore(relational, telemetry)


def _user(store: PersistentStore, email: str = "p@example.com") -> str:
    return store.create_user(
        email=email, password_hash="h", display_name="P", birth_year=1990
    ).id


def test_user_round_trip(store: PersistentStore) -> None:
    user_id = _user(store)
    assert store.get_user(user_id).email == "p@example.com"
    # email lookup is case-insensitive on the stored normalization
    assert store.get_user_by_email("P@example.com").id == user_id
    with pytest.raises(ValueError):
        store.create_user(email="p@example.com", password_hash="h", display_name="X", birth_year=None)


def test_daily_plan_round_trip(store: PersistentStore) -> None:
    user_id = _user(store)
    plan = DailyPlanPolicy().generate(
        user_id=user_id,
        plan_date=date.today(),
        task_catalog=CORE_TASKS,
        recent_domain_scores={},
        light_mode=False,
    )
    store.save_daily_plan(plan)

    fetched = store.get_daily_plan(user_id=user_id, plan_date=date.today())
    assert fetched.id == plan.id
    assert len(fetched.items) == len(plan.items)
    assert [item.task_slug for item in fetched.items] == [item.task_slug for item in plan.items]
    assert store.get_daily_plan_by_id(plan.id).id == plan.id


def test_session_trials_persist_through_telemetry(store: PersistentStore) -> None:
    user_id = _user(store, email="s@example.com")
    plan = DailyPlanPolicy().generate(
        user_id=user_id, plan_date=date.today(), task_catalog=CORE_TASKS,
        recent_domain_scores={}, light_mode=False,
    )
    store.save_daily_plan(plan)
    session = store.create_session(user_id=user_id, daily_plan_id=plan.id)
    run = store.add_task_run(session=session, task_slug="visual-n-back", task_version="1.0.0")
    store.add_trials(
        session=session,
        task_run_id=run.id,
        trials=[
            TrialRecord(trial_index=1, stimulus={"p": 1}, response={"k": "match"}, correct=True, reaction_ms=700),
            TrialRecord(trial_index=2, stimulus={"p": 2}, response={"k": "none"}, correct=False, reaction_ms=820),
        ],
    )

    # Re-fetch from telemetry: trials survived the round trip.
    refetched = store.get_session(session_id=session.id, user_id=user_id)
    assert refetched.task_runs[0].task_slug == "visual-n-back"
    assert len(refetched.task_runs[0].trials) == 2
    assert refetched.task_runs[0].trials[0].reaction_ms == 700

    store.complete_session(session)
    completed = store.completed_sessions_for_user(user_id)
    assert len(completed) == 1
    assert completed[0].status == "completed"
    assert len(completed[0].all_trials()) == 2


def test_persistent_store_enforces_session_guards(store: PersistentStore) -> None:
    user_id = _user(store, email="g@example.com")
    session = store.create_session(user_id=user_id, daily_plan_id="plan_x")
    store.complete_session(session)
    with pytest.raises(SessionNotActive):
        store.add_task_run(session=session, task_slug="visual-n-back", task_version="1.0.0")


def test_difficulty_snapshot_round_trip(store: PersistentStore) -> None:
    user_id = _user(store, email="d@example.com")
    store.save_difficulty_snapshot(
        user_id=user_id, task_slug="stroop", level=4, policy_version="difficulty-policy-v1"
    )
    assert store.get_difficulty_level(user_id=user_id, task_slug="stroop") == 4
    # absent task falls back to default
    assert store.get_difficulty_level(user_id=user_id, task_slug="visual-n-back") == 2
