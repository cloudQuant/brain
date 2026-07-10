from __future__ import annotations

from dataclasses import dataclass, field
from datetime import UTC, date, datetime
from uuid import uuid4

from app.domains.training.errors import SessionNotActive, TrialIndexConflict
from app.domains.training.models import DailyPlan, SessionRecord, TaskRunRecord, TrialRecord, new_id
from app.domains.training.scoring import build_export, build_family_summary
from app.domains.users.models import UserRecord


@dataclass
class InMemoryStore:
    """In-memory Store implementation for unit tests and dev without a DB.

    Enforces session lifecycle invariants (FR-6): a non-active session cannot
    receive task runs or trials, completion is idempotent, and trial indices
    are unique per run - closing the score-grinding loophole.
    """

    users_by_id: dict[str, UserRecord] = field(default_factory=dict)
    user_ids_by_email: dict[str, str] = field(default_factory=dict)
    daily_plans: dict[tuple[str, date], DailyPlan] = field(default_factory=dict)
    sessions: dict[str, SessionRecord] = field(default_factory=dict)
    difficulty_levels: dict[tuple[str, str], int] = field(default_factory=dict)
    consent_grants: set[tuple[str, str]] = field(default_factory=set)
    audit_logs: list[dict[str, object]] = field(default_factory=list)

    def create_user(
        self,
        *,
        email: str,
        password_hash: str,
        display_name: str,
        birth_year: int | None,
    ) -> UserRecord:
        normalized_email = email.strip().lower()
        if normalized_email in self.user_ids_by_email:
            raise ValueError("email_taken")
        user = UserRecord(
            id=f"user_{uuid4().hex}",
            email=normalized_email,
            password_hash=password_hash,
            display_name=display_name.strip() or normalized_email.split("@")[0],
            birth_year=birth_year,
            preferences={
                "font_scale": 1.0,
                "sound_enabled": True,
                "reduced_motion": False,
                "training_pace": "normal",
            },
            status="active",
            created_at=datetime.now(UTC),
        )
        self.users_by_id[user.id] = user
        self.user_ids_by_email[user.email] = user.id
        return user

    def get_user_by_email(self, email: str) -> UserRecord | None:
        user_id = self.user_ids_by_email.get(email.strip().lower())
        if not user_id:
            return None
        return self.users_by_id.get(user_id)

    def get_user(self, user_id: str) -> UserRecord | None:
        return self.users_by_id.get(user_id)

    def save_daily_plan(self, plan: DailyPlan) -> DailyPlan:
        self.daily_plans[(plan.user_id, plan.plan_date)] = plan
        return plan

    def get_daily_plan(self, *, user_id: str, plan_date: date) -> DailyPlan | None:
        return self.daily_plans.get((user_id, plan_date))

    def get_daily_plan_by_id(self, plan_id: str) -> DailyPlan | None:
        for plan in self.daily_plans.values():
            if plan.id == plan_id:
                return plan
        return None

    def create_session(self, *, user_id: str, daily_plan_id: str) -> SessionRecord:
        session = SessionRecord(
            id=new_id("session"),
            user_id=user_id,
            daily_plan_id=daily_plan_id,
            status="active",
            started_at=datetime.now(UTC),
        )
        self.sessions[session.id] = session
        return session

    def get_session(self, *, session_id: str, user_id: str) -> SessionRecord | None:
        session = self.sessions.get(session_id)
        if not session or session.user_id != user_id:
            return None
        return session

    def add_task_run(
        self,
        *,
        session: SessionRecord,
        task_slug: str,
        task_version: str,
    ) -> TaskRunRecord:
        if session.status != "active":
            raise SessionNotActive(session.id, session.status)
        run = TaskRunRecord(
            id=new_id("task_run"),
            task_slug=task_slug,
            task_version=task_version,
            started_at=datetime.now(UTC),
        )
        session.task_runs.append(run)
        return run

    def add_trials(
        self,
        *,
        session: SessionRecord,
        task_run_id: str,
        trials: list[TrialRecord],
    ) -> int:
        if session.status != "active":
            raise SessionNotActive(session.id, session.status)
        task_run = next((run for run in session.task_runs if run.id == task_run_id), None)
        if not task_run:
            return 0
        existing_indices = {trial.trial_index for trial in task_run.trials}
        for trial in trials:
            if trial.trial_index in existing_indices:
                raise TrialIndexConflict(task_run_id, trial.trial_index)
            existing_indices.add(trial.trial_index)
        task_run.trials.extend(trials)
        return len(trials)

    def complete_session(self, session: SessionRecord) -> SessionRecord:
        # Idempotent: completing an already-completed session is a no-op (FR-6).
        if session.status == "completed":
            return session
        session.status = "completed"
        session.completed_at = datetime.now(UTC)
        return session

    def completed_sessions_for_user(self, user_id: str) -> list[SessionRecord]:
        return [
            session
            for session in self.sessions.values()
            if session.user_id == user_id and session.status == "completed"
        ]

    def save_difficulty_snapshot(
        self,
        *,
        user_id: str,
        task_slug: str,
        level: int,
        policy_version: str,
    ) -> None:
        _ = policy_version
        self.difficulty_levels[(user_id, task_slug)] = level

    def get_difficulty_level(self, *, user_id: str, task_slug: str, default: int = 2) -> int:
        return self.difficulty_levels.get((user_id, task_slug), default)

    def delete_user(self, user_id: str) -> None:
        self.users_by_id.pop(user_id, None)
        self.user_ids_by_email = {email: uid for email, uid in self.user_ids_by_email.items() if uid != user_id}
        self.daily_plans = {key: plan for key, plan in self.daily_plans.items() if key[0] != user_id}
        self.sessions = {sid: s for sid, s in self.sessions.items() if s.user_id != user_id}
        self.difficulty_levels = {(u, t): lvl for (u, t), lvl in self.difficulty_levels.items() if u != user_id}
        self.consent_grants = {(u, v) for (u, v) in self.consent_grants if u != user_id and v != user_id}

    def create_export(self, user_id: str) -> dict[str, object]:
        return build_export(self.get_user(user_id), self.completed_sessions_for_user(user_id))

    def grant_consent(self, *, user_id: str, viewer_user_id: str) -> str:
        self.consent_grants.add((user_id, viewer_user_id))
        return f"consent_{user_id}_{viewer_user_id}"

    def revoke_consent(self, *, user_id: str, viewer_user_id: str) -> None:
        self.consent_grants.discard((user_id, viewer_user_id))

    def has_consent(self, *, user_id: str, viewer_user_id: str) -> bool:
        return (user_id, viewer_user_id) in self.consent_grants

    def list_outgoing_grants(self, user_id: str) -> list[dict[str, object]]:
        result: list[dict[str, object]] = []
        for owner_id, viewer_id in self.consent_grants:
            if owner_id == user_id:
                viewer = self.get_user(viewer_id)
                result.append(
                    {"viewer_user_id": viewer_id, "viewer_email": viewer.email if viewer else None, "status": "active"}
                )
        return result

    def list_incoming_grants(self, user_id: str) -> list[dict[str, object]]:
        result: list[dict[str, object]] = []
        for owner_id, viewer_id in self.consent_grants:
            if viewer_id == user_id:
                owner = self.get_user(owner_id)
                result.append(
                    {"user_id": owner_id, "user_email": owner.email if owner else None, "status": "active"}
                )
        return result

    def family_monthly_summary(self, user_id: str) -> dict[str, object]:
        return build_family_summary(user_id, self.completed_sessions_for_user(user_id))

    def write_audit(
        self,
        *,
        user_id: str | None,
        action: str,
        resource_type: str,
        resource_id: str | None,
    ) -> None:
        self.audit_logs.append(
            {
                "user_id": user_id,
                "action": action,
                "resource_type": resource_type,
                "resource_id": resource_id,
                "created_at": datetime.now(UTC).isoformat(),
            }
        )
