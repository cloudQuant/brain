from __future__ import annotations

from datetime import date
from typing import Protocol, runtime_checkable

from app.domains.baseline.models import BaselineProfile, BaselineTaskResult
from app.domains.gamification.models import StreakInfo, UserAchievement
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

    def latest_session_for_plan(self, *, user_id: str, daily_plan_id: str) -> SessionRecord | None:
        """Most recent session (any status) for the plan - drives resume (FR-6)."""
        ...

    def interrupt_session(self, session: SessionRecord) -> SessionRecord:
        """Mark an active session interrupted (FR-6). Idempotent; a completed
        session is left unchanged."""
        ...

    def resume_session(self, session: SessionRecord) -> SessionRecord:
        """Reactivate an interrupted session (FR-6). Idempotent; a completed
        session is left unchanged."""
        ...

    def add_task_run(
        self, *, session: SessionRecord, task_slug: str, task_version: str
    ) -> TaskRunRecord:
        """Append a task run to an active session. Raises TaskRunConflict if a
        run for ``task_slug`` already exists in the session (FR-6: a finished
        task is never re-scored) and SessionNotActive if the session is not active."""
        ...

    def complete_task_run(
        self, *, session: SessionRecord, task_run_id: str
    ) -> TaskRunRecord | None:
        """Mark a task run finished (sets completed_at). Idempotent. Returns the
        run, or None if ``task_run_id`` is not in the session. Raises
        SessionNotActive if the session is not active."""
        ...

    def add_trials(
        self, *, session: SessionRecord, task_run_id: str, trials: list[TrialRecord]
    ) -> int: ...

    def complete_session(self, session: SessionRecord) -> SessionRecord: ...

    def completed_sessions_for_user(self, user_id: str) -> list[SessionRecord]: ...

    def sessions_with_completed_task_runs_for_user(
        self, user_id: str
    ) -> list[SessionRecord]:
        """Sessions in any state that contain at least one completed task run.

        Unlike the calendar projection, this query retains trial summaries so
        progress domains and task history can use completed runs as facts.
        """
        ...

    def sessions_for_user(self, user_id: str) -> list[SessionRecord]:
        """All session states with calendar fields; raw trials are not guaranteed."""
        ...

    def save_difficulty_snapshot(
        self, *, user_id: str, task_slug: str, level: int, policy_version: str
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

    def generate_monthly_report(self, user_id: str, viewer_id: str) -> dict[str, object]: ...

    def write_audit(
        self, *, user_id: str | None, action: str, resource_type: str, resource_id: str | None
    ) -> None: ...

    # EPIC-1: Baseline Assessment
    def run_baseline_assessment(
        self, *, user_id: str, results: list[BaselineTaskResult]
    ) -> BaselineProfile: ...

    def get_baseline_profile(self, user_id: str) -> BaselineProfile | None: ...

    # EPIC-2: Gamification
    def get_streak(self, user_id: str) -> StreakInfo: ...

    def list_achievements(self, user_id: str) -> list[dict[str, object]]: ...

    def unlock_achievements(
        self, user_id: str, streak: StreakInfo, completed_sessions: int
    ) -> list[UserAchievement]: ...

    # EPIC-3: Reminders
    def get_reminder_preference(self, user_id: str) -> dict[str, object]: ...

    def update_reminder_preference(
        self, user_id: str, preference: dict[str, object]
    ) -> dict[str, object]: ...

    # EPIC-10: Wellbeing
    def log_mood(self, user_id: str, entry: dict[str, object]) -> dict[str, object]: ...

    def get_mood_history(self, user_id: str, days: int = 30) -> list[dict[str, object]]: ...

    # EPIC-12: Data retention
    def get_data_retention(self, user_id: str) -> dict[str, object]: ...

    def update_data_retention(self, user_id: str, days: int) -> dict[str, object]: ...

    # Refresh token (EPIC-3 from v1)
    def create_refresh_token(
        self, *, user_id: str, jti: str, hashed_token: str, expires_at, device_info: str | None = None
    ) -> str: ...

    def revoke_refresh_token(self, *, jti: str) -> bool: ...

    def invalidate_user_tokens(self, *, user_id: str) -> None: ...

    def is_token_revoked(self, *, jti: str) -> bool: ...
