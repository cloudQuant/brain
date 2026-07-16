"""V1 API router — composition layer.

The original monolithic routes.py (1013 lines, 52 endpoints) has been split
into domain-specific modules under ``endpoints/``.  Shared helpers, Pydantic
request models, FastAPI dependencies, and service singletons live in
``_shared.py``.

This module simply imports each domain router and composes them into the
single ``router`` that ``main.py`` includes with ``settings.api_prefix``.

Backward-compatibility re-exports
---------------------------------
* ``apply_difficulty_adjustments`` — imported from ``_shared`` so that
  ``tests/unit/test_difficulty_wiring.py`` can keep using
  ``from app.api.v1.routes import apply_difficulty_adjustments``.
"""
from __future__ import annotations

from fastapi import APIRouter

from app.api.v1._shared import apply_difficulty_adjustments  # noqa: F401  (re-export)
from app.api.v1.endpoints.auth import router as auth_router
from app.api.v1.endpoints.baseline import router as baseline_router
from app.api.v1.endpoints.consent_family import router as consent_family_router
from app.api.v1.endpoints.experiments import router as experiments_router
from app.api.v1.endpoints.gamification import router as gamification_router
from app.api.v1.endpoints.health import router as health_router
from app.api.v1.endpoints.progress import router as progress_router
from app.api.v1.endpoints.sessions import router as sessions_router
from app.api.v1.endpoints.tasks import router as tasks_router
from app.api.v1.endpoints.users import router as users_router
from app.api.v1.endpoints.wellbeing import router as wellbeing_router

router = APIRouter()

router.include_router(health_router)
router.include_router(auth_router)
router.include_router(baseline_router)
router.include_router(tasks_router)
router.include_router(sessions_router)
router.include_router(progress_router)
router.include_router(experiments_router)
router.include_router(consent_family_router)
router.include_router(gamification_router)
router.include_router(wellbeing_router)
router.include_router(users_router)
