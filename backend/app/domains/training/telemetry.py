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

    def completed_sessions_for_user(self, user_id: str) -> list[SessionRecord]: ...

    def delete_sessions_for_user(self, user_id: str) -> None: ...
