import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from app.core.config import Settings
from app.core.security import hash_password
from app.main import create_app


def test_register_rejects_invalid_email() -> None:
    client = TestClient(create_app())
    response = client.post(
        "/api/v1/auth/register",
        json={"email": "not-an-email", "password": "StrongPass1"},
    )
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "validation_error"


def test_login_rate_limited_after_threshold() -> None:
    app = create_app()
    app.state.auth_limiter.window_seconds = 3600
    app.state.store.create_user(
        email="rate@example.com",
        password_hash=hash_password("StrongPass1"),
        display_name="Rate",
        birth_year=None,
    )
    client = TestClient(app)

    for _ in range(5):
        response = client.post(
            "/api/v1/auth/login",
            json={"email": "rate@example.com", "password": "StrongPass1"},
        )
        assert response.status_code == 200

    blocked = client.post(
        "/api/v1/auth/login",
        json={"email": "rate@example.com", "password": "StrongPass1"},
    )
    assert blocked.status_code == 429
    assert blocked.json()["error"]["code"] == "rate_limited"


def test_settings_reject_default_secret_in_production(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("BRAINDAILY_ENVIRONMENT", "production")
    monkeypatch.setenv("BRAINDAILY_STORE_BACKEND", "persistent")
    monkeypatch.setenv("BRAINDAILY_JWT_SECRET", "dev-secret-change-me")
    with pytest.raises(ValidationError):
        Settings()


def test_settings_accept_custom_secret_in_production(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("BRAINDAILY_ENVIRONMENT", "production")
    monkeypatch.setenv("BRAINDAILY_STORE_BACKEND", "persistent")
    monkeypatch.setenv("BRAINDAILY_JWT_SECRET", "a-real-production-secret")
    settings = Settings()
    assert settings.jwt_secret == "a-real-production-secret"


def test_settings_reject_memory_store_in_production(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("BRAINDAILY_ENVIRONMENT", "production")
    monkeypatch.setenv("BRAINDAILY_STORE_BACKEND", "memory")
    monkeypatch.setenv("BRAINDAILY_JWT_SECRET", "a-real-production-secret")

    with pytest.raises(ValidationError, match="memory store backend"):
        Settings()


def test_verify_password_handles_malformed_hash() -> None:
    from app.core.security import verify_password

    assert verify_password("anything", "not-a-valid-hash") is False
