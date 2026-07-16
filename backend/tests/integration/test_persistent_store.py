from dataclasses import replace
from datetime import UTC, date, datetime, timedelta

import mongomock
import pytest
from sqlalchemy import create_engine, event, text
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app.domains.gamification.models import StreakInfo
from app.domains.tasks.catalog import CORE_TASKS
from app.domains.training.errors import SessionNotActive
from app.domains.training.models import TrialRecord
from app.domains.training.policies import DailyPlanPolicy
from app.infrastructure.mysql.models import AchievementDefinition, Base
from app.infrastructure.mysql.relational import SqlAlchemyRelational
from app.infrastructure.mysql.seeds import achievement_seed_rows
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


def _single_task_plan(
    store: PersistentStore, user_id: str, task_slug: str = "visual-n-back"
):
    generated = DailyPlanPolicy().generate(
        user_id=user_id,
        plan_date=date.today(),
        task_catalog=CORE_TASKS,
        recent_domain_scores={},
        light_mode=False,
    )
    selected_item = next(item for item in generated.items if item.task_slug == task_slug)
    plan = replace(
        generated,
        items=[selected_item],
        estimated_minutes=selected_item.estimated_minutes,
    )
    return store.save_daily_plan(plan)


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
    plan = _single_task_plan(store, user_id)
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

    store.complete_task_run(session=session, task_run_id=run.id)
    store.complete_session(session)
    completed = store.completed_sessions_for_user(user_id)
    assert len(completed) == 1
    assert completed[0].status == "completed"
    assert len(completed[0].all_trials()) == 2


def test_sessions_for_user_includes_every_session_status(store: PersistentStore) -> None:
    user_id = _user(store, email="all-sessions@example.com")
    plan = _single_task_plan(store, user_id)
    active = store.create_session(user_id=user_id, daily_plan_id=plan.id)
    interrupted = store.create_session(user_id=user_id, daily_plan_id=plan.id)
    store.interrupt_session(interrupted)
    completed = store.create_session(user_id=user_id, daily_plan_id=plan.id)
    completed_run = store.add_task_run(
        session=completed, task_slug="visual-n-back", task_version="1.0.0"
    )
    store.add_trials(
        session=completed, task_run_id=completed_run.id,
        trials=[TrialRecord(
            trial_index=1, stimulus={"position": 1}, response={"key": "match"},
            correct=True, reaction_ms=700,
        )],
    )
    store.complete_task_run(session=completed, task_run_id=completed_run.id)
    store.complete_session(completed)
    other_user_session = store.create_session(
        user_id=_user(store, email="other@example.com"), daily_plan_id="other_plan"
    )

    sessions = store.sessions_for_user(user_id)

    assert {session.id for session in sessions} == {active.id, interrupted.id, completed.id}
    assert other_user_session.id not in {session.id for session in sessions}


def test_sessions_for_user_excludes_trial_payload_but_keeps_calendar_fields(
    store: PersistentStore,
) -> None:
    user_id = _user(store, email="calendar-projection@example.com")
    plan = _single_task_plan(store, user_id)
    session = store.create_session(user_id=user_id, daily_plan_id=plan.id)
    run = store.add_task_run(
        session=session, task_slug="visual-n-back", task_version="1.0.0"
    )
    store.add_trials(
        session=session,
        task_run_id=run.id,
        trials=[
            TrialRecord(
                trial_index=1,
                stimulus={"large": "raw-payload"},
                response={"key": "match"},
                correct=True,
                reaction_ms=700,
            )
        ],
    )
    store.complete_task_run(session=session, task_run_id=run.id)

    calendar_session = store.sessions_for_user(user_id)[0]

    assert calendar_session.id == session.id
    assert calendar_session.status == "active"
    assert calendar_session.task_runs[0].task_slug == "visual-n-back"
    assert calendar_session.task_runs[0].completed_at is not None
    assert calendar_session.task_runs[0].trials == []
    assert len(store.get_session(session_id=session.id, user_id=user_id).task_runs[0].trials) == 1


def test_sessions_with_completed_task_runs_keeps_trials_from_incomplete_sessions(
    store: PersistentStore,
) -> None:
    user_id = _user(store, email="progress-facts@example.com")
    plan = _single_task_plan(store, user_id)
    session = store.create_session(user_id=user_id, daily_plan_id=plan.id)
    run = store.add_task_run(
        session=session, task_slug="visual-n-back", task_version="1.0.0"
    )
    store.add_trials(
        session=session,
        task_run_id=run.id,
        trials=[
            TrialRecord(
                trial_index=1,
                stimulus={"position": 1},
                response={"key": "match"},
                correct=True,
                reaction_ms=700,
            )
        ],
    )
    store.complete_task_run(session=session, task_run_id=run.id)
    store.interrupt_session(session)

    [progress_session] = store.sessions_with_completed_task_runs_for_user(user_id)

    assert progress_session.status == "interrupted"
    assert progress_session.task_runs[0].completed_at is not None
    assert len(progress_session.task_runs[0].trials) == 1


def test_persistent_store_enforces_session_guards(store: PersistentStore) -> None:
    user_id = _user(store, email="g@example.com")
    plan = _single_task_plan(store, user_id)
    session = store.create_session(user_id=user_id, daily_plan_id=plan.id)
    run = store.add_task_run(
        session=session, task_slug="visual-n-back", task_version="1.0.0"
    )
    store.add_trials(
        session=session, task_run_id=run.id,
        trials=[TrialRecord(
            trial_index=1, stimulus={"position": 1}, response={"key": "match"},
            correct=True, reaction_ms=700,
        )],
    )
    store.complete_task_run(session=session, task_run_id=run.id)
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


def test_refresh_token_lookup_and_revocation_use_jti(store: PersistentStore) -> None:
    user_id = _user(store, email="refresh-token@example.com")
    jti = "refresh-jti-not-primary-key"
    created_jti = store.create_refresh_token(
        user_id=user_id,
        jti=jti,
        hashed_token="hashed-token",
        expires_at=datetime.now(UTC) + timedelta(days=1),
    )

    assert created_jti == jti
    assert store.is_token_revoked(jti=jti) is False
    assert store.revoke_refresh_token(jti=jti) is True
    assert store.is_token_revoked(jti=jti) is True


def test_invalidate_user_tokens_only_revokes_target_users_tokens(
    store: PersistentStore,
) -> None:
    target_user_id = _user(store, email="invalidate-target@example.com")
    other_user_id = _user(store, email="invalidate-other@example.com")
    expires_at = datetime.now(UTC) + timedelta(days=1)
    for jti in ("target-jti-1", "target-jti-2"):
        store.create_refresh_token(
            user_id=target_user_id,
            jti=jti,
            hashed_token=f"hash-{jti}",
            expires_at=expires_at,
        )
    store.create_refresh_token(
        user_id=other_user_id,
        jti="other-jti",
        hashed_token="hash-other",
        expires_at=expires_at,
    )

    store.invalidate_user_tokens(user_id=target_user_id)

    assert store.is_token_revoked(jti="target-jti-1") is True
    assert store.is_token_revoked(jti="target-jti-2") is True
    assert store.is_token_revoked(jti="other-jti") is False


def test_achievement_unlock_and_list_use_canonical_mysql_models(
    store: PersistentStore,
) -> None:
    with store._relational._engine.connect() as connection:
        connection.execute(text("PRAGMA foreign_keys=ON"))
    with Session(store._relational._engine) as session:
        session.add_all(
            [AchievementDefinition(**row) for row in achievement_seed_rows()]
        )
        session.commit()
    user_id = _user(store, email="achievement@example.com")

    unlocked = store.unlock_achievements(
        user_id,
        StreakInfo(
            user_id=user_id,
            current_streak=1,
            longest_streak=1,
            last_training_date="2026-07-16",
        ),
        completed_sessions=1,
    )
    listed = store.list_achievements(user_id)

    assert "first_session" in {achievement.achievement_id for achievement in unlocked}
    first_session = next(
        achievement
        for achievement in listed
        if achievement["achievement_id"] == "first_session"
    )
    assert first_session["metadata"] == {}


def test_mood_entry_round_trip_generates_identifier(store: PersistentStore) -> None:
    user_id = _user(store, email="mood@example.com")

    created = store.log_mood(
        user_id,
        {
            "mood_score": 4,
            "energy_level": 3,
            "stress_level": 2,
            "sleep_hours": 7.5,
            "sleep_quality": 4,
            "tags": ["rested"],
            "note": "状态不错",
        },
    )
    history = store.get_mood_history(user_id)

    assert created["id"].startswith("mood_")
    assert history[0]["id"] == created["id"]
    assert history[0]["tags"] == ["rested"]


def test_persistent_store_close_releases_mongo_client_and_relational_engine() -> None:
    engine = create_engine("sqlite:///:memory:")
    disposed_engines: list[object] = []
    event.listen(
        engine,
        "engine_disposed",
        lambda disposed_engine: disposed_engines.append(disposed_engine),
    )

    class MongoClient:
        def __init__(self) -> None:
            self.close_calls = 0

        def close(self) -> None:
            self.close_calls += 1

    mongo_client = MongoClient()
    store = PersistentStore(
        SqlAlchemyRelational(engine),
        mongomock.MongoClient()["close_test"],
        mongo_client=mongo_client,
    )

    store.close()

    assert mongo_client.close_calls == 1
    assert disposed_engines == [engine]
