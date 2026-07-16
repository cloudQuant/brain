from __future__ import annotations

import importlib
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from app.core.config import Settings
from app.infrastructure.memory.repositories import InMemoryStore
from app.infrastructure.mysql import relational as relational_module
from app.infrastructure.mysql.relational import SqlAlchemyRelational
from app.main import _default_store, create_app

BACKEND_ROOT = Path(__file__).parents[2]


def test_store_backend_defaults_to_persistent(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.delenv("BRAINDAILY_STORE_BACKEND")
    settings = Settings(environment="development", _env_file=None)

    assert settings.store_backend == "persistent"


def test_memory_backend_selects_in_memory_store_only_in_test() -> None:
    settings = Settings(environment="test", store_backend="memory", _env_file=None)

    assert isinstance(_default_store(settings), InMemoryStore)


def test_development_environment_rejects_memory_backend() -> None:
    with pytest.raises(ValidationError, match="only allowed in test"):
        Settings(
            environment="development",
            store_backend="memory",
            _env_file=None,
        )


def test_persistent_backend_invokes_factory_in_development(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    sentinel = object()
    calls: list[tuple[str, str, str]] = []

    def fake_factory(mysql_url: str, mongo_url: str, mongo_database: str) -> object:
        calls.append((mysql_url, mongo_url, mongo_database))
        return sentinel

    monkeypatch.setattr(
        "app.infrastructure.persistent.create_persistent_store", fake_factory
    )
    settings = Settings(
        environment="development",
        store_backend="persistent",
        mysql_url="mysql://test",
        mongodb_url="mongodb://test",
        mongodb_database="test-db",
        _env_file=None,
    )

    assert _default_store(settings) is sentinel
    assert calls == [("mysql://test", "mongodb://test", "test-db")]


def test_invalid_store_backend_fails_settings_validation() -> None:
    with pytest.raises(ValidationError):
        Settings(store_backend="invalid", _env_file=None)


def test_non_development_environment_rejects_memory_backend() -> None:
    with pytest.raises(ValidationError, match="only allowed in test"):
        Settings(
            environment="production",
            store_backend="memory",
            jwt_secret="production-secret",
            _env_file=None,
        )


def test_create_app_preserves_a_falsey_injected_store() -> None:
    class FalseyStore(InMemoryStore):
        def __bool__(self) -> bool:
            return False

    store = FalseyStore()

    assert create_app(store).state.store is store


def test_main_module_has_no_eager_application_instance() -> None:
    main_module = importlib.import_module("app.main")

    assert not hasattr(main_module, "app")


def test_docker_uses_uvicorn_application_factory() -> None:
    dockerfile = (BACKEND_ROOT / "Dockerfile").read_text(encoding="utf-8")

    assert "app.main:create_app" in dockerfile
    assert '"--factory"' in dockerfile
    assert "app.main:app" not in dockerfile


def test_create_app_closes_injected_store_on_shutdown() -> None:
    class ClosableStore(InMemoryStore):
        def __init__(self) -> None:
            super().__init__()
            self.close_calls = 0

        def close(self) -> None:
            self.close_calls += 1

    store = ClosableStore()

    with TestClient(create_app(store)):
        pass

    assert store.close_calls == 1


def test_create_app_shutdown_accepts_store_without_close() -> None:
    store = InMemoryStore()

    with TestClient(create_app(store)) as client:
        assert client.app.state.store is store


def test_for_url_does_not_create_schema_by_default(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    engine = object()
    create_all_calls: list[object] = []
    monkeypatch.setattr(relational_module, "create_engine", lambda *args, **kwargs: engine)
    monkeypatch.setattr(
        relational_module.Base.metadata,
        "create_all",
        lambda bound_engine: create_all_calls.append(bound_engine),
    )

    relational = SqlAlchemyRelational.for_url("mysql+pymysql://test")

    assert relational._engine is engine
    assert create_all_calls == []


def test_for_url_creates_schema_only_when_explicitly_requested(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    engine = object()
    create_all_calls: list[object] = []
    monkeypatch.setattr(relational_module, "create_engine", lambda *args, **kwargs: engine)
    monkeypatch.setattr(
        relational_module.Base.metadata,
        "create_all",
        lambda bound_engine: create_all_calls.append(bound_engine),
    )

    SqlAlchemyRelational.for_url("mysql+pymysql://test", create_schema=True)

    assert create_all_calls == [engine]
