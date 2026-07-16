"""Baseline assessment endpoints."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Request, status

from app.api.v1._shared import (
    BaselineAssessmentRequest,
    BaselineResultsRequest,
    current_user,
    data,
    store_from,
)
from app.core.errors import AppError
from app.domains.baseline.models import BaselineTaskResult
from app.domains.users.models import UserRecord

router = APIRouter()


@router.post("/baseline-assessments", status_code=status.HTTP_201_CREATED)
def create_baseline_assessment(
    payload: BaselineAssessmentRequest,
    user: UserRecord = Depends(current_user),
) -> dict[str, object]:
    return data({
        "id": f"baseline_{user.id}", "user_id": user.id, "status": "recorded",
        "domains": payload.domains, "disclaimer": "这不是医疗诊断，仅用于个性化起始难度。",
    })


@router.post("/baseline/results", status_code=status.HTTP_201_CREATED)
def submit_baseline_results(
    request: Request, payload: BaselineResultsRequest,
    user: UserRecord = Depends(current_user),
) -> dict[str, object]:
    store = store_from(request)
    results = [
        BaselineTaskResult(
            task_slug=r["task_slug"], accuracy=r["accuracy"],
            median_reaction_ms=r.get("median_reaction_ms"),
            total_trials=r["total_trials"], completed=r["completed"],
        ) for r in payload.results
    ]
    profile = store.run_baseline_assessment(user_id=user.id, results=results)
    store.write_audit(user_id=user.id, action="baseline_complete", resource_type="baseline", resource_id=profile.id)
    return data({
        "id": profile.id, "user_id": profile.user_id,
        "domain_scores": profile.domain_scores,
        "recommended_level": profile.recommended_level,
        "baseline_status": profile.baseline_status,
        "disclaimer": profile.disclaimer,
    })


@router.get("/baseline/profile")
def get_baseline_profile(request: Request, user: UserRecord = Depends(current_user)) -> dict[str, object]:
    store = store_from(request)
    profile = store.get_baseline_profile(user.id)
    if not profile:
        raise AppError(code="not_found", message="Baseline not found", status_code=404)
    return data(profile)
