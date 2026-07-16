from __future__ import annotations

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.v1.routes import router as v1_router
from app.core.config import Settings, get_settings
from app.core.errors import install_error_handlers
from app.core.middleware import RequestContextMiddleware
from app.core.rate_limit import RateLimiter
from app.domains.training.store import Store
from app.infrastructure.memory.repositories import InMemoryStore


@asynccontextmanager
async def _lifespan(app: FastAPI) -> AsyncIterator[None]:
    try:
        yield
    finally:
        close_store = getattr(app.state.store, "close", None)
        if callable(close_store):
            close_store()


def _default_store(settings: Settings) -> Store:
    if settings.store_backend == "memory":
        return InMemoryStore()

    from app.infrastructure.persistent import create_persistent_store

    return create_persistent_store(
        settings.mysql_url, settings.mongodb_url, settings.mongodb_database
    )


def create_app(store: Store | None = None) -> FastAPI:
    settings = get_settings()
    app = FastAPI(
        title=settings.app_name,
        version="0.1.0",
        docs_url="/docs",
        openapi_url="/openapi.json",
        lifespan=_lifespan,
    )
    app.state.store = store if store is not None else _default_store(settings)
    app.state.auth_limiter = RateLimiter(
        max_calls=settings.auth_rate_limit_max,
        window_seconds=settings.auth_rate_limit_window,
    )
    install_error_handlers(app)
    app.add_middleware(RequestContextMiddleware)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    app.include_router(v1_router, prefix=settings.api_prefix)
    return app
