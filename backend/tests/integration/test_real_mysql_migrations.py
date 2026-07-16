from __future__ import annotations

import json
import os
import socket
from pathlib import Path

import pytest
from alembic.config import Config
from sqlalchemy import create_engine, inspect, text

from alembic import command

ROOT_MYSQL_URL = os.getenv(
    "BRAINDAILY_TEST_MYSQL_ROOT_URL",
    "mysql+pymysql://root:braindaily-root@127.0.0.1:3307/",
)
DATABASE_NAME = "braindaily_migration_history_test"
BACKEND_ROOT = Path(__file__).resolve().parents[2]


def _mysql_reachable() -> bool:
    try:
        with socket.create_connection(("127.0.0.1", 3307), timeout=2):
            return True
    except OSError:
        return False


pytestmark = pytest.mark.skipif(
    not _mysql_reachable(),
    reason="MySQL 3307 not reachable (run: docker compose up mysql)",
)


def _alembic_config(database_url: str) -> Config:
    config = Config(str(BACKEND_ROOT / "alembic.ini"))
    config.set_main_option("script_location", str(BACKEND_ROOT / "alembic"))
    config.set_main_option("sqlalchemy.url", database_url)
    return config


def test_real_historical_v2_mysql_upgrades_twice_without_data_loss(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    root_engine = create_engine(ROOT_MYSQL_URL)
    with root_engine.begin() as connection:
        connection.execute(text(f"DROP DATABASE IF EXISTS {DATABASE_NAME}"))
        connection.execute(text(f"CREATE DATABASE {DATABASE_NAME}"))
    root_engine.dispose()

    database_url = f"{ROOT_MYSQL_URL}{DATABASE_NAME}"
    monkeypatch.setenv("BRAINDAILY_MYSQL_URL", database_url)
    config = _alembic_config(database_url)
    try:
        # Build the exact historical schema through the real Alembic chain,
        # stop at v2, and add representative business data before upgrading.
        command.upgrade(config, "202607130001")
        engine = create_engine(database_url)
        with engine.begin() as connection:
            connection.execute(
                text(
                    "INSERT INTO users (id, email, password_hash, status) "
                    "VALUES ('history-user', 'history@example.com', 'hash', 'active')"
                )
            )
            connection.execute(
                text(
                    "INSERT INTO user_profiles "
                    "(user_id, display_name, birth_year, preferences_json, baseline_status) "
                    "VALUES ('history-user', 'History', 1990, :preferences, 'not_started')"
                ),
                {"preferences": json.dumps({"mode": "standard"})},
            )
            connection.execute(
                text(
                    "INSERT INTO daily_plans "
                    "(id, user_id, plan_date, status, estimated_minutes) "
                    "VALUES ('history-plan', 'history-user', '2026-07-16', 'ready', 12)"
                )
            )
            connection.execute(
                text(
                    "INSERT INTO daily_plan_items "
                    "(id, plan_id, task_slug, task_version, sequence, domain, "
                    "estimated_minutes, config_json) "
                    "VALUES ('history-item', 'history-plan', 'stroop', '1.0.0', 1, "
                    "'attention_control', 2, :config)"
                ),
                {"config": json.dumps({"trials": 12})},
            )
            connection.execute(
                text(
                    "INSERT INTO session_summaries "
                    "(id, user_id, daily_plan_id, mongo_session_id, started_at, "
                    "status, total_minutes) VALUES "
                    "('history-summary', 'history-user', 'history-plan', "
                    "'history-mongo', '2026-07-16 08:00:00', 'interrupted', 1)"
                )
            )

        assert "deleted_at" not in {
            column["name"] for column in inspect(engine).get_columns("session_summaries")
        }
        engine.dispose()

        command.upgrade(config, "head")
        command.upgrade(config, "head")

        engine = create_engine(database_url)
        with engine.connect() as connection:
            assert connection.scalar(
                text("SELECT version_num FROM alembic_version")
            ) == "202607160002"
            assert connection.scalar(
                text("SELECT COUNT(*) FROM users WHERE id = 'history-user'")
            ) == 1
            assert connection.scalar(
                text("SELECT COUNT(*) FROM daily_plans WHERE id = 'history-plan'")
            ) == 1
            assert connection.scalar(
                text(
                    "SELECT COUNT(*) FROM session_summaries "
                    "WHERE id = 'history-summary' AND status = 'interrupted'"
                )
            ) == 1
        inspector = inspect(engine)
        assert "refresh_tokens" in inspector.get_table_names()
        assert "deleted_at" in {
            column["name"] for column in inspector.get_columns("session_summaries")
        }
        engine.dispose()
    finally:
        cleanup_engine = create_engine(ROOT_MYSQL_URL)
        with cleanup_engine.begin() as connection:
            connection.execute(text(f"DROP DATABASE IF EXISTS {DATABASE_NAME}"))
        cleanup_engine.dispose()
