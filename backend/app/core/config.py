from __future__ import annotations

from functools import lru_cache
from pydantic import Field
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


@lru_cache
def get_settings() -> Settings:
    return Settings()
