from __future__ import annotations

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.v1.routes import router as v1_router
from app.core.config import get_settings
from app.core.errors import install_error_handlers
from app.core.rate_limit import RateLimiter
from app.infrastructure.memory.repositories import InMemoryStore


def _default_store(settings: object) -> object:
    # Production boots against real MySQL + MongoDB; dev/test use the in-memory
    # store so unit tests stay fast and DB-free.
    if getattr(settings, "environment", "development") == "production":
        from app.infrastructure.persistent import create_persistent_store

        return create_persistent_store(
            settings.mysql_url, settings.mongodb_url, settings.mongodb_database
        )
    return InMemoryStore()


def create_app(store: InMemoryStore | None = None) -> FastAPI:
    settings = get_settings()
    app = FastAPI(
        title=settings.app_name,
        version="0.1.0",
        docs_url="/docs",
        openapi_url="/openapi.json",
    )
    app.state.store = store or _default_store(settings)
    app.state.auth_limiter = RateLimiter(max_calls=5, window_seconds=60)
    install_error_handlers(app)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    app.include_router(v1_router, prefix=settings.api_prefix)
    return app


app = create_app()
