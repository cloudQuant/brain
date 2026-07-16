from __future__ import annotations

import os
import socket
from datetime import date

import pytest

from app.domains.tasks.catalog import CORE_TASKS
from app.domains.training.models import TrialRecord
from app.domains.training.policies import DailyPlanPolicy
from app.infrastructure.mysql.relational import SqlAlchemyRelational
from app.infrastructure.persistent import PersistentStore
from app.infrastructure.telemetry.mongo import MongoTelemetry

ROOT_MYSQL_URL = os.getenv(
    "BRAINDAILY_TEST_MYSQL_ROOT_URL",
    "mysql+pymysql://root:braindaily-root@127.0.0.1:3307/",
)
MONGO_URL = os.getenv("BRAINDAILY_TEST_MONGODB_URL", "mongodb://127.0.0.1:27018")
MONGO_DB = "braindaily_real_test"


def _reachable(host: str, port: int) -> bool:
    try:
        with socket.create_connection((host, port), timeout=2):
            return True
    except OSError:
        return False


pytestmark = pytest.mark.skipif(
    not (_reachable("127.0.0.1", 3307) and _reachable("127.0.0.1", 27018)),
    reason="MySQL 3307 / MongoDB 27018 not reachable (run: docker compose up mysql mongodb)",
)


@pytest.fixture
def store() -> PersistentStore:
    from pymongo import MongoClient
    from sqlalchemy import create_engine, text

    engine = create_engine(ROOT_MYSQL_URL)
    with engine.connect() as conn:
        conn.execute(text("CREATE DATABASE IF NOT EXISTS braindaily_test"))
        conn.commit()
    engine.dispose()

    relational = SqlAlchemyRelational.for_url(
        ROOT_MYSQL_URL + "braindaily_test", create_schema=True
    )
    client = MongoClient(MONGO_URL)
    database = client[MONGO_DB]
    database["sessions"].delete_many({})
    yield PersistentStore(relational, MongoTelemetry(database))

    database["sessions"].delete_many({})
    client.close()
    drop_engine = create_engine(ROOT_MYSQL_URL)
    with drop_engine.connect() as conn:
        conn.execute(text("DROP DATABASE IF EXISTS braindaily_test"))
        conn.commit()
    drop_engine.dispose()


def test_real_mysql_mongo_round_trip(store: PersistentStore) -> None:
    user = store.create_user(
        email="real-rt@example.com", password_hash="h", display_name="R", birth_year=1990
    )
    assert store.get_user(user.id).email == "real-rt@example.com"

    plan = DailyPlanPolicy().generate(
        user_id=user.id,
        plan_date=date.today(),
        task_catalog=CORE_TASKS,
        recent_domain_scores={},
        light_mode=False,
        selected_task_slugs=["visual-n-back"],
    )
    store.save_daily_plan(plan)
    fetched = store.get_daily_plan(user_id=user.id, plan_date=date.today())
    assert fetched.id == plan.id
    assert len(fetched.items) == len(plan.items)

    session = store.create_session(user_id=user.id, daily_plan_id=plan.id)
    run = store.add_task_run(
        session=session, task_slug="visual-n-back", task_version="1.0.0"
    )
    store.add_trials(
        session=session,
        task_run_id=run.id,
        trials=[
            TrialRecord(
                trial_index=1, stimulus={"p": 1}, response={"k": "match"}, correct=True, reaction_ms=700
            )
        ],
    )
    completed_run = store.complete_task_run(session=session, task_run_id=run.id)
    assert completed_run is not None
    store.complete_session(session)

    completed = store.completed_sessions_for_user(user.id)
    assert len(completed) == 1
    assert len(completed[0].all_trials()) == 1

    export = store.create_export(user.id)
    assert export["completed_sessions"] == 1
    summary = store.family_monthly_summary(user.id)
    assert summary["completed_sessions"] == 1
    assert "trials" not in summary  # NFR-11: no raw trials to family viewer

    store.delete_user(user.id)
    assert store.get_user(user.id) is None
    assert store.completed_sessions_for_user(user.id) == []  # telemetry deleted too
