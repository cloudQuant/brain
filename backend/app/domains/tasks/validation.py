from __future__ import annotations

from app.core.errors import AppError
from app.domains.tasks.catalog import TaskMetadata


def validate_trial_schema(
    task: TaskMetadata,
    *,
    stimulus: dict[str, object],
    response: dict[str, object],
    reaction_ms: int | None,
) -> None:
    """Validate a trial against its task's telemetry schema (FR-12).

    Lightweight boundary check: every trial needs a non-empty stimulus and
    response, and reaction-based schemas require a measured reaction_ms.
    """
    if not stimulus or not response:
        raise AppError(
            code="validation_error",
            message="Trial stimulus and response are required",
            status_code=422,
            details=[{"field": "stimulus", "message": "non-empty stimulus and response required"}],
        )

    if task.telemetry_schema == "trial.reaction.v1" and reaction_ms is None:
        raise AppError(
            code="validation_error",
            message=f"Task {task.slug} requires reaction_ms",
            status_code=422,
            details=[{"field": "reaction_ms", "message": "reaction_ms required for reaction trials"}],
        )
