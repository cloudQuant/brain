from __future__ import annotations

from datetime import UTC, datetime

from app.domains.training.errors import SessionNotActive, TrialIndexConflict
from app.domains.training.models import SessionRecord, TaskRunRecord, TrialRecord, new_id
from app.domains.training.telemetry import Telemetry
from app.infrastructure.mysql.relational import SqlAlchemyRelational
from app.infrastructure.telemetry.mongo import MongoTelemetry


class PersistentStore:
    """Store backed by a relational DB (MySQL/SQLite) + telemetry (MongoDB).

    Respects AD-1/AD-2/AD-3: relational owns users/plans/summaries/difficulty,
    telemetry owns sessions/task_runs/trials, and completing a session writes a
    relational summary (outbox-lite) without a distributed transaction.
    """

    def __init__(self, relational: SqlAlchemyRelational, telemetry: Telemetry) -> None:
        self._relational = relational
        self._telemetry = telemetry

    def create_user(self, *, email, password_hash, display_name, birth_year):
        return self._relational.create_user(
            email=email,
            password_hash=password_hash,
            display_name=display_name,
            birth_year=birth_year,
        )

    def get_user(self, user_id):
        return self._relational.get_user(user_id)

    def get_user_by_email(self, email):
        return self._relational.get_user_by_email(email)

    def save_daily_plan(self, plan):
        return self._relational.save_daily_plan(plan)

    def get_daily_plan(self, *, user_id, plan_date):
        return self._relational.get_daily_plan(user_id=user_id, plan_date=plan_date)

    def get_daily_plan_by_id(self, plan_id):
        return self._relational.get_daily_plan_by_id(plan_id)

    def create_session(self, *, user_id, daily_plan_id):
        return self._telemetry.create_session(user_id=user_id, daily_plan_id=daily_plan_id)

    def get_session(self, *, session_id, user_id):
        return self._telemetry.get_session(session_id=session_id, user_id=user_id)

    def add_task_run(self, *, session: SessionRecord, task_slug: str, task_version: str) -> TaskRunRecord:
        if session.status != "active":
            raise SessionNotActive(session.id, session.status)
        run = TaskRunRecord(
            id=new_id("task_run"),
            task_slug=task_slug,
            task_version=task_version,
            started_at=datetime.now(UTC),
        )
        session.task_runs.append(run)
        self._telemetry.save_session(session)
        return run

    def add_trials(self, *, session: SessionRecord, task_run_id: str, trials: list[TrialRecord]) -> int:
        if session.status != "active":
            raise SessionNotActive(session.id, session.status)
        run = next((r for r in session.task_runs if r.id == task_run_id), None)
        if not run:
            return 0
        existing = {trial.trial_index for trial in run.trials}
        for trial in trials:
            if trial.trial_index in existing:
                raise TrialIndexConflict(task_run_id, trial.trial_index)
            existing.add(trial.trial_index)
        run.trials.extend(trials)
        self._telemetry.save_session(session)
        return len(trials)

    def complete_session(self, session: SessionRecord) -> SessionRecord:
        if session.status == "completed":
            return session
        session.status = "completed"
        session.completed_at = datetime.now(UTC)
        self._telemetry.save_session(session)

        trials = session.all_trials()
        correct = sum(1 for trial in trials if trial.correct)
        accuracy = round(correct / len(trials), 4) if trials else None
        self._relational.upsert_session_summary(
            user_id=session.user_id,
            daily_plan_id=session.daily_plan_id,
            mongo_session_id=session.id,
            started_at=session.started_at,
            completed_at=session.completed_at,
            status="completed",
            total_minutes=0,
            accuracy=accuracy,
        )
        return session

    def completed_sessions_for_user(self, user_id):
        return self._telemetry.completed_sessions_for_user(user_id)

    def save_difficulty_snapshot(self, *, user_id, task_slug, level, policy_version):
        self._relational.save_difficulty_snapshot(
            user_id=user_id, task_slug=task_slug, level=level, policy_version=policy_version
        )

    def get_difficulty_level(self, *, user_id, task_slug, default=2):
        return self._relational.get_difficulty_level(
            user_id=user_id, task_slug=task_slug, default=default
        )

    def delete_user(self, user_id: str) -> None:
        # Delete telemetry first, then relational (cascades the rest). AD-3: no
        # cross-DB transaction; a repair job would reconcile stragglers.
        self._telemetry.delete_sessions_for_user(user_id)
        self._relational.delete_user(user_id)

    def create_export(self, user_id: str) -> dict[str, object]:
        from app.domains.training.scoring import build_export

        return build_export(
            self._relational.get_user(user_id),
            self._telemetry.completed_sessions_for_user(user_id),
        )

    def grant_consent(self, *, user_id: str, viewer_user_id: str) -> str:
        return self._relational.grant_consent(user_id=user_id, viewer_user_id=viewer_user_id)

    def revoke_consent(self, *, user_id: str, viewer_user_id: str) -> None:
        self._relational.revoke_consent(user_id=user_id, viewer_user_id=viewer_user_id)

    def has_consent(self, *, user_id: str, viewer_user_id: str) -> bool:
        return self._relational.has_consent(user_id=user_id, viewer_user_id=viewer_user_id)

    def list_outgoing_grants(self, user_id: str) -> list[dict[str, object]]:
        return self._relational.list_outgoing_grants(user_id)

    def list_incoming_grants(self, user_id: str) -> list[dict[str, object]]:
        return self._relational.list_incoming_grants(user_id)

    def family_monthly_summary(self, user_id: str) -> dict[str, object]:
        from app.domains.training.scoring import build_family_summary

        return build_family_summary(user_id, self._telemetry.completed_sessions_for_user(user_id))

    def write_audit(self, *, user_id, action, resource_type, resource_id) -> None:
        self._relational.write_audit(
            user_id=user_id, action=action, resource_type=resource_type, resource_id=resource_id
        )


def create_persistent_store(mysql_url: str, mongo_url: str, mongo_database: str) -> PersistentStore:
    """Production factory: relational MySQL + MongoDB telemetry."""
    from pymongo import MongoClient

    relational = SqlAlchemyRelational.for_url(mysql_url)
    client = MongoClient(mongo_url)
    telemetry = MongoTelemetry(client[mongo_database])
    return PersistentStore(relational, telemetry)
