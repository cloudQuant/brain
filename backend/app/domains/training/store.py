from __future__ import annotations

from datetime import date
from typing import Protocol, runtime_checkable

from app.domains.training.models import DailyPlan, SessionRecord, TaskRunRecord, TrialRecord
from app.domains.users.models import UserRecord


@runtime_checkable
class Store(Protocol):
    """Persistence boundary for the training domain.

    Routes depend on this interface, not a concrete implementation, so the
    in-memory store (tests/dev) and the persistent store (MySQL + MongoDB prod)
    are interchangeable (NFR-12/13/14, repository pattern).
    """

    def create_user(
        self,
        *,
        email: str,
        password_hash: str,
        display_name: str,
        birth_year: int | None,
    ) -> UserRecord: ...

    def get_user(self, user_id: str) -> UserRecord | None: ...

    def get_user_by_email(self, email: str) -> UserRecord | None: ...

    def save_daily_plan(self, plan: DailyPlan) -> DailyPlan: ...

    def get_daily_plan(self, *, user_id: str, plan_date: date) -> DailyPlan | None: ...

    def get_daily_plan_by_id(self, plan_id: str) -> DailyPlan | None: ...

    def create_session(self, *, user_id: str, daily_plan_id: str) -> SessionRecord: ...

    def get_session(self, *, session_id: str, user_id: str) -> SessionRecord | None: ...

    def add_task_run(
        self,
        *,
        session: SessionRecord,
        task_slug: str,
        task_version: str,
    ) -> TaskRunRecord: ...

    def add_trials(
        self,
        *,
        session: SessionRecord,
        task_run_id: str,
        trials: list[TrialRecord],
    ) -> int: ...

    def complete_session(self, session: SessionRecord) -> SessionRecord: ...

    def completed_sessions_for_user(self, user_id: str) -> list[SessionRecord]: ...

    def save_difficulty_snapshot(
        self,
        *,
        user_id: str,
        task_slug: str,
        level: int,
        policy_version: str,
    ) -> None: ...

    def get_difficulty_level(self, *, user_id: str, task_slug: str, default: int = 2) -> int: ...

    # Privacy, export, and family sharing (FR-19/FR-21/FR-22, NFR-11)

    def delete_user(self, user_id: str) -> None: ...

    def create_export(self, user_id: str) -> dict[str, object]: ...

    def grant_consent(self, *, user_id: str, viewer_user_id: str) -> str: ...

    def revoke_consent(self, *, user_id: str, viewer_user_id: str) -> None: ...

    def has_consent(self, *, user_id: str, viewer_user_id: str) -> bool: ...

    def list_outgoing_grants(self, user_id: str) -> list[dict[str, object]]: ...

    def list_incoming_grants(self, user_id: str) -> list[dict[str, object]]: ...

    def family_monthly_summary(self, user_id: str) -> dict[str, object]: ...

    def write_audit(
        self,
        *,
        user_id: str | None,
        action: str,
        resource_type: str,
        resource_id: str | None,
    ) -> None: ...
