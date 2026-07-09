from __future__ import annotations

from functools import lru_cache

from pydantic import Field, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_prefix="BRAINDAILY_")

    app_name: str = "BrainDaily"
    environment: str = "development"
    api_prefix: str = "/api/v1"
    jwt_secret: str = Field(default="dev-secret-change-me")
    jwt_algorithm: str = "HS256"
    access_token_minutes: int = 60
    mysql_url: str = "mysql+pymysql://braindaily:braindaily@localhost:3306/braindaily"
    mongodb_url: str = "mongodb://localhost:27017"
    mongodb_database: str = "braindaily"
    cors_origins: list[str] = ["http://localhost:5173", "http://127.0.0.1:5173"]

    @model_validator(mode="after")
    def _fail_fast_on_default_secret(self) -> "Settings":
        # NFR-9: never boot a non-development environment with the placeholder secret.
        if self.environment != "development" and self.jwt_secret == "dev-secret-change-me":
            raise ValueError(
                "BRAINDAILY_JWT_SECRET must be set in non-development environments"
            )
        return self


@lru_cache
def get_settings() -> Settings:
    return Settings()
