"""Health check endpoints."""

from __future__ import annotations

from datetime import datetime, timezone

from fastapi import APIRouter, Request

from app.api.v1._shared import data

router = APIRouter()


@router.get("/health")
def health() -> dict[str, object]:
    return data({"service": "braindaily-api", "status": "ok", "checked_at": datetime.now(timezone.utc).isoformat()})


@router.get("/health/detailed")
def health_detailed(request: Request) -> dict[str, object]:
    checks: dict[str, object] = {}
    overall_status = "ok"
    store = request.app.state.store
    try:
        if hasattr(store, "_relational"):
            from sqlalchemy import text
            with store._relational._sessionmaker() as sess:
                sess.execute(text("SELECT 1"))
            checks["mysql"] = {"status": "connected"}
        else:
            checks["mysql"] = {"status": "skipped", "reason": "using in-memory store"}
    except Exception as exc:
        checks["mysql"] = {"status": "error", "detail": str(exc)}
        overall_status = "degraded"
    try:
        if hasattr(store, "_telemetry"):
            store._telemetry._sessions.database.command("ping")
            checks["mongodb"] = {"status": "connected"}
        else:
            checks["mongodb"] = {"status": "skipped", "reason": "using in-memory store"}
    except Exception as exc:
        checks["mongodb"] = {"status": "error", "detail": str(exc)}
        overall_status = "degraded"
    return data({"service": "braindaily-api", "status": overall_status,
                 "checked_at": datetime.now(timezone.utc).isoformat(), "checks": checks})
