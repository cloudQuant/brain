"""Experiment framework endpoints: feature flags, assignment, results."""
from __future__ import annotations

from fastapi import APIRouter, Depends

from app.api.v1._shared import (
    _experiment_service,
    _feature_flag_service,
    current_user,
    data,
)
from app.domains.users.models import UserRecord

router = APIRouter()


@router.get("/experiments/flags")
def list_feature_flags(user: UserRecord = Depends(current_user)) -> dict[str, object]:
    """List all feature flags and their status."""
    _ = user
    flags = _feature_flag_service.list_flags()
    return data([
        {
            "key": f.key,
            "enabled": f.enabled,
            "status": f.status.value,
            "rollout_percentage": f.rollout_percentage,
            "description": f.description,
        }
        for f in flags
    ])


@router.get("/experiments/flags/{key}/status")
def check_feature_flag(key: str, user: UserRecord = Depends(current_user)) -> dict[str, object]:
    """Check if a feature flag is enabled for the current user."""
    enabled = _feature_flag_service.is_enabled(key, user.id)
    return data({"key": key, "enabled": enabled})


@router.post("/experiments/assign")
def assign_experiment(
    payload: dict[str, str],
    user: UserRecord = Depends(current_user),
) -> dict[str, object]:
    """Assign a user to an experiment variant."""
    experiment_key = payload.get("experiment_key", "")
    assignment = _experiment_service.assign_variant(experiment_key, user.id)
    return data({
        "experiment_key": assignment.experiment_key,
        "variant": assignment.variant,
        "user_id": assignment.user_id,
    })


@router.get("/experiments/results/{experiment_key}")
def get_experiment_results(
    experiment_key: str,
    user: UserRecord = Depends(current_user),
) -> dict[str, object]:
    """Get current experiment results."""
    results = _experiment_service.get_experiment_results(experiment_key)
    return data({"experiment_key": experiment_key, "results": results})
