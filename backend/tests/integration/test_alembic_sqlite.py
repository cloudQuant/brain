from __future__ import annotations

from pathlib import Path

import pytest
from alembic.config import Config
from sqlalchemy import create_engine, inspect, select
from sqlalchemy.orm import Session

from alembic import command
from app.infrastructure.mysql.models import Base, SessionSummary, User

BACKEND_ROOT = Path(__file__).parents[2]


def _upgrade_head(database_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    database_url = f"sqlite:///{database_path}"
    monkeypatch.setenv("BRAINDAILY_MYSQL_URL", database_url)
    config = Config(str(BACKEND_ROOT / "alembic.ini"))
    config.set_main_option("script_location", str(BACKEND_ROOT / "alembic"))
    command.upgrade(config, "head")


def test_empty_database_upgrades_to_head_and_matches_session_summary_orm(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    database_path = tmp_path / "clean.sqlite3"

    _upgrade_head(database_path, monkeypatch)

    engine = create_engine(f"sqlite:///{database_path}")
    assert "deleted_at" in {
        column["name"] for column in inspect(engine).get_columns("session_summaries")
    }
    with Session(engine) as session:
        assert session.scalars(select(SessionSummary)).all() == []


def test_historical_create_all_database_is_adopted_without_losing_users(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    database_path = tmp_path / "historical.sqlite3"
    engine = create_engine(f"sqlite:///{database_path}")
    Base.metadata.create_all(engine)
    with Session(engine) as session:
        session.add(
            User(
                id="legacy-user",
                email="legacy@example.com",
                password_hash="hash",
                status="active",
            )
        )
        session.commit()
    engine.dispose()

    _upgrade_head(database_path, monkeypatch)

    engine = create_engine(f"sqlite:///{database_path}")
    with Session(engine) as session:
        assert session.get(User, "legacy-user").email == "legacy@example.com"
    assert inspect(engine).get_table_names().count("users") == 1


def test_partial_initial_database_keeps_users_and_creates_missing_tables(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    database_path = tmp_path / "partial.sqlite3"
    engine = create_engine(f"sqlite:///{database_path}")
    User.__table__.create(engine)
    with Session(engine) as session:
        session.add(
            User(
                id="partial-user",
                email="partial@example.com",
                password_hash="hash",
                status="active",
            )
        )
        session.commit()
    engine.dispose()

    _upgrade_head(database_path, monkeypatch)

    engine = create_engine(f"sqlite:///{database_path}")
    tables = set(inspect(engine).get_table_names())
    assert {"users", "user_profiles", "session_summaries", "refresh_tokens"} <= tables
    with Session(engine) as session:
        assert session.get(User, "partial-user").email == "partial@example.com"


def test_database_already_stamped_at_v2_receives_session_summary_repair(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A deployed v2 database must receive fixes from a later revision."""
    database_path = tmp_path / "stamped-v2.sqlite3"
    engine = create_engine(f"sqlite:///{database_path}")
    Base.metadata.create_all(engine)
    with engine.begin() as connection:
        connection.exec_driver_sql("ALTER TABLE session_summaries DROP COLUMN deleted_at")
        connection.exec_driver_sql(
            "CREATE TABLE alembic_version (version_num VARCHAR(32) NOT NULL)"
        )
        connection.exec_driver_sql(
            "INSERT INTO alembic_version (version_num) VALUES ('202607130001')"
        )
    engine.dispose()

    _upgrade_head(database_path, monkeypatch)

    engine = create_engine(f"sqlite:///{database_path}")
    assert "deleted_at" in {
        column["name"] for column in inspect(engine).get_columns("session_summaries")
    }
