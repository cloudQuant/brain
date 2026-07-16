from __future__ import annotations

from typing import Literal

from pydantic import Field, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_prefix="BRAINDAILY_")

    app_name: str = "BrainDaily"
    environment: str = "development"
    store_backend: Literal["memory", "persistent"] = "persistent"
    api_prefix: str = "/api/v1"
    jwt_secret: str = Field(default="dev-secret-change-me")
    jwt_algorithm: str = "HS256"
    access_token_minutes: int = 60
    mysql_url: str = "mysql+pymysql://braindaily:braindaily@localhost:3306/braindaily"
    mongodb_url: str = "mongodb://localhost:27017"
    mongodb_database: str = "braindaily"
    cors_origins: list[str] = ["http://localhost:5173", "http://127.0.0.1:5173"]
    # Auth throttling (FR-20, NFR-9). Configurable so test/E2E backends - where
    # many registrations share one loopback IP - can raise the ceiling without
    # weakening the production default.
    auth_rate_limit_max: int = 5
    auth_rate_limit_window: float = 60.0

    @model_validator(mode="after")
    def _fail_fast_on_default_secret(self) -> Settings:
        if self.environment != "test" and self.store_backend == "memory":
            raise ValueError("memory store backend is only allowed in test")
        if (
            self.environment not in {"development", "test"}
            and self.jwt_secret == "dev-secret-change-me"
        ):
            raise ValueError(
                "BRAINDAILY_JWT_SECRET must be set in non-development environments"
            )
        return self


def get_settings() -> Settings:
    return Settings()
