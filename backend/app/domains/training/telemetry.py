from __future__ import annotations

from typing import Protocol, runtime_checkable

from app.domains.training.models import SessionRecord


@runtime_checkable
class Telemetry(Protocol):
    """High-volume training telemetry boundary (AD-2: MongoDB owns sessions).

    Sessions, task runs, and trials live here; relational business truth
    (users, plans, summaries, difficulty) lives in the relational store.
    """

    def create_session(self, *, user_id: str, daily_plan_id: str) -> SessionRecord: ...

    def get_session(self, *, session_id: str, user_id: str) -> SessionRecord | None: ...

    def save_session(self, session: SessionRecord) -> None: ...

    def latest_session_for_plan(
        self, *, user_id: str, daily_plan_id: str
    ) -> SessionRecord | None:
        """Most recent session of any status for the plan (FR-6 resume lookup)."""
        ...

    def completed_sessions_for_user(self, user_id: str) -> list[SessionRecord]: ...

    def sessions_with_completed_task_runs_for_user(
        self, user_id: str
    ) -> list[SessionRecord]:
        """All session states with completed runs and their trial data."""
        ...

    def sessions_for_user(self, user_id: str) -> list[SessionRecord]:
        """All session states with calendar fields; raw trials may be projected out."""
        ...

    def delete_sessions_for_user(self, user_id: str) -> None: ...

    def record_baseline_event(
        self, *, user_id: str, task_slug: str, accuracy: float, reaction_ms: int | None
    ) -> None: ...
