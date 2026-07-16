from __future__ import annotations

from datetime import UTC, datetime

from app.domains.baseline.models import BaselineProfile, BaselineTaskResult
from app.domains.gamification.models import StreakInfo, UserAchievement
from app.domains.training.errors import SessionNotActive, TaskRunConflict, TrialIndexConflict
from app.domains.training.models import (
    SessionRecord,
    TaskRunRecord,
    TrainingIntegrityError,
    TrialRecord,
    new_id,
    require_task_in_daily_plan,
    validate_session_completion,
)
from app.domains.training.telemetry import Telemetry
from app.infrastructure.mysql.relational import SqlAlchemyRelational
from app.infrastructure.telemetry.mongo import MongoTelemetry


class PersistentStore:
    """Store backed by a relational DB (MySQL/SQLite) + telemetry (MongoDB).

    Respects AD-1/AD-2/AD-3: relational owns users/plans/summaries/difficulty,
    telemetry owns sessions/task_runs/trials, and completing a session writes a
    relational summary (outbox-lite) without a distributed transaction.
    """

    def __init__(
        self,
        relational: SqlAlchemyRelational,
        telemetry: Telemetry,
        *,
        mongo_client: object | None = None,
    ) -> None:
        self._relational = relational
        self._telemetry = telemetry
        self._mongo_client = mongo_client

    def close(self) -> None:
        close_mongo = getattr(self._mongo_client, "close", None)
        if callable(close_mongo):
            close_mongo()
        self._relational.close()

    def create_user(self, *, email, password_hash, display_name, birth_year):
        return self._relational.create_user(
            email=email, password_hash=password_hash,
            display_name=display_name, birth_year=birth_year,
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

    def latest_session_for_plan(self, *, user_id, daily_plan_id):
        return self._telemetry.latest_session_for_plan(
            user_id=user_id, daily_plan_id=daily_plan_id
        )

    def interrupt_session(self, session: SessionRecord) -> SessionRecord:
        if session.status == "active":
            session.status = "interrupted"
            self._telemetry.save_session(session)
        return session

    def resume_session(self, session: SessionRecord) -> SessionRecord:
        if session.status == "interrupted":
            session.status = "active"
            self._telemetry.save_session(session)
        return session

    def add_task_run(self, *, session: SessionRecord, task_slug: str, task_version: str) -> TaskRunRecord:
        if session.status != "active":
            raise SessionNotActive(session.id, session.status)
        require_task_in_daily_plan(
            self.get_daily_plan_by_id(session.daily_plan_id), task_slug
        )
        if any(run.task_slug == task_slug for run in session.task_runs):
            raise TaskRunConflict(session.id, task_slug)
        run = TaskRunRecord(
            id=new_id("task_run"), task_slug=task_slug,
            task_version=task_version, started_at=datetime.now(UTC),
        )
        session.task_runs.append(run)
        self._telemetry.save_session(session)
        return run

    def complete_task_run(self, *, session: SessionRecord, task_run_id: str) -> TaskRunRecord | None:
        if session.status != "active":
            raise SessionNotActive(session.id, session.status)
        run = next((r for r in session.task_runs if r.id == task_run_id), None)
        if not run:
            return None
        if run.completed_at is not None:
            return run
        if not run.trials:
            raise TrainingIntegrityError(
                code="task_run_has_no_trials",
                message="Task run must contain at least one trial before completion",
                details={"task_run_id": task_run_id},
            )
        run.completed_at = datetime.now(UTC)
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
        validate_session_completion(
            session, self.get_daily_plan_by_id(session.daily_plan_id)
        )
        session.status = "completed"
        session.completed_at = datetime.now(UTC)
        self._telemetry.save_session(session)

        trials = session.all_trials()
        correct = sum(1 for trial in trials if trial.correct)
        accuracy = round(correct / len(trials), 4) if trials else None
        self._relational.upsert_session_summary(
            user_id=session.user_id, daily_plan_id=session.daily_plan_id,
            mongo_session_id=session.id, started_at=session.started_at,
            completed_at=session.completed_at, status="completed",
            total_minutes=0, accuracy=accuracy,
        )
        return session

    def completed_sessions_for_user(self, user_id):
        return self._telemetry.completed_sessions_for_user(user_id)

    def sessions_with_completed_task_runs_for_user(self, user_id):
        return self._telemetry.sessions_with_completed_task_runs_for_user(user_id)

    def sessions_for_user(self, user_id):
        return self._telemetry.sessions_for_user(user_id)

    def save_difficulty_snapshot(self, *, user_id, task_slug, level, policy_version):
        self._relational.save_difficulty_snapshot(
            user_id=user_id, task_slug=task_slug, level=level, policy_version=policy_version
        )

    def get_difficulty_level(self, *, user_id, task_slug, default=2):
        return self._relational.get_difficulty_level(
            user_id=user_id, task_slug=task_slug, default=default
        )

    def delete_user(self, user_id: str) -> None:
        self._telemetry.delete_sessions_for_user(user_id)
        self._relational.delete_user(user_id)

    def create_export(self, user_id: str) -> dict[str, object]:
        from app.domains.training.scoring import build_export
        user = self._relational.get_user(user_id)
        sessions = self.completed_sessions_for_user(user_id)
        export_data = build_export(user, sessions)
        self._relational.create_export_job(user_id=user_id, data=export_data)
        return export_data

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

    def generate_monthly_report(self, user_id: str, viewer_id: str) -> dict[str, object]:
        """Generate a JSON monthly report for family sharing (EPIC-13)."""
        from datetime import date, datetime

        from app.domains.training.scoring import build_family_summary
        sessions = self._telemetry.completed_sessions_for_user(user_id)
        summary = build_family_summary(user_id, sessions)
        return {
            "user_id": user_id,
            "viewer_id": viewer_id,
            "generated_at": datetime.now(UTC).isoformat(),
            "report_month": date.today().strftime("%Y-%m"),
            "completed_sessions": summary.get("completed_sessions", 0),
            "total_trials": summary.get("total_trials", 0),
            "overall_accuracy": summary.get("overall_accuracy"),
            "disclaimer": summary.get("disclaimer", ""),
            "trend": summary.get("trend", "insufficient_data"),
        }

    def write_audit(self, *, user_id, action, resource_type, resource_id) -> None:
        self._relational.write_audit(
            user_id=user_id, action=action, resource_type=resource_type, resource_id=resource_id
        )

    def create_refresh_token(
        self, *, user_id, jti, hashed_token, expires_at, device_info=None
    ) -> str:
        return self._relational.create_refresh_token(
            user_id=user_id, jti=jti, hashed_token=hashed_token,
            expires_at=expires_at, device_info=device_info,
        )

    def revoke_refresh_token(self, *, jti):
        return self._relational.revoke_refresh_token(jti=jti)

    def invalidate_user_tokens(self, *, user_id):
        self._relational.invalidate_user_tokens(user_id=user_id)

    def is_token_revoked(self, *, jti):
        return self._relational.is_token_revoked(jti=jti)

    # EPIC-1: Baseline Assessment
    def run_baseline_assessment(
        self, *, user_id: str, results: list[BaselineTaskResult]
    ) -> BaselineProfile:
        from app.domains.baseline.policy import BaselinePolicy
        policy = BaselinePolicy()
        profile = policy.compute_profile(user_id=user_id, results=results)
        self._relational.save_baseline_profile(profile)
        for r in results:
            self._telemetry.record_baseline_event(
                user_id=user_id, task_slug=r.task_slug,
                accuracy=r.accuracy, reaction_ms=r.median_reaction_ms,
            )
        # Update user baseline_status
        self._relational.update_baseline_status(user_id, profile.baseline_status)
        return profile

    def get_baseline_profile(self, user_id: str) -> BaselineProfile | None:
        return self._relational.get_baseline_profile(user_id)

    # EPIC-2: Gamification
    def get_streak(self, user_id: str) -> StreakInfo:
        from app.domains.gamification.streak_engine import StreakEngine
        engine = StreakEngine(self._telemetry)
        return engine.calculate_streak(user_id)

    def list_achievements(self, user_id: str) -> list[dict[str, object]]:
        return self._relational.list_user_achievements(user_id)

    def unlock_achievements(
        self, user_id: str, streak: StreakInfo, completed_sessions: int
    ) -> list[UserAchievement]:
        from app.domains.gamification.streak_engine import StreakEngine
        engine = StreakEngine(self._telemetry)
        new_achievements = engine.check_and_unlock(user_id, streak, completed_sessions)
        self._relational.unlock_achievements(user_id, new_achievements)
        return new_achievements

    # EPIC-3: Reminders
    def get_reminder_preference(self, user_id: str) -> dict[str, object]:
        return self._relational.get_reminder_preference(user_id)

    def update_reminder_preference(
        self, user_id: str, preference: dict[str, object]
    ) -> dict[str, object]:
        return self._relational.update_reminder_preference(user_id, preference)

    # EPIC-10: Wellbeing
    def log_mood(self, user_id: str, entry: dict[str, object]) -> dict[str, object]:
        return self._relational.log_mood(user_id, entry)

    def get_mood_history(self, user_id: str, days: int = 30) -> list[dict[str, object]]:
        return self._relational.get_mood_history(user_id, days=days)

    # EPIC-12: Data retention
    def get_data_retention(self, user_id: str) -> dict[str, object]:
        return self._relational.get_data_retention(user_id)

    def update_data_retention(self, user_id: str, days: int) -> dict[str, object]:
        return self._relational.update_data_retention(user_id, days)


def create_persistent_store(mysql_url: str, mongo_url: str, mongo_database: str) -> PersistentStore:
    """Production factory: relational MySQL + MongoDB telemetry."""
    from pymongo import MongoClient
    relational = SqlAlchemyRelational.for_url(mysql_url)
    client = MongoClient(mongo_url)
    telemetry = MongoTelemetry(client[mongo_database])
    return PersistentStore(relational, telemetry, mongo_client=client)
