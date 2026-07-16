"""In-memory store for testing and development."""

from __future__ import annotations

from datetime import timezone, date, datetime
from typing import Any

from app.domains.baseline.models import BaselineProfile, BaselineTaskResult
from app.domains.gamification.models import StreakInfo, UserAchievement
from app.domains.training.errors import SessionNotActive, TaskRunConflict, TrialIndexConflict
from app.domains.training.models import (
    DailyPlan,
    SessionRecord,
    TaskRunRecord,
    TrainingIntegrityError,
    TrialRecord,
    require_task_in_daily_plan,
    validate_session_completion,
)
from app.domains.training.store import Store
from app.domains.users.models import UserRecord


class InMemoryStore(Store):
    """In-memory persistence for tests and dev."""

    def __init__(self) -> None:
        self._users: dict[str, UserRecord] = {}
        self._plans: dict[str, DailyPlan] = {}
        self._sessions: dict[str, SessionRecord] = {}
        self._difficulty: dict[str, dict[str, int]] = {}  # user_id -> {task_slug: level}
        self._baselines: dict[str, BaselineProfile] = {}
        self._achievements: dict[str, list[UserAchievement]] = {}
        self._reminders: dict[str, dict[str, object]] = {}
        self._moods: dict[str, list[dict[str, object]]] = {}
        self._retention: dict[str, dict[str, object]] = {}
        self._consents: dict[str, dict[str, str]] = {}  # user_id -> {viewer_user_id: email}

    def create_user(
        self, *, email: str, password_hash: str, display_name: str, birth_year: int | None
    ) -> UserRecord:
        from app.domains.training.models import new_id
        user_id = new_id("user")
        user = UserRecord(
            id=user_id, email=email, password_hash=password_hash,
            display_name=display_name, birth_year=birth_year,
            preferences={"light_mode": False, "sound_enabled": True},
            status="active", created_at=datetime.now(timezone.utc),
        )
        self._users[user_id] = user
        return user

    def get_user(self, user_id: str) -> UserRecord | None:
        return self._users.get(user_id)

    def get_user_by_email(self, email: str) -> UserRecord | None:
        for u in self._users.values():
            if u.email == email.strip().lower():
                return u
        return None

    def save_daily_plan(self, plan: DailyPlan) -> DailyPlan:
        self._plans[plan.id] = plan
        return plan

    def get_daily_plan(self, *, user_id: str, plan_date: date) -> DailyPlan | None:
        for p in self._plans.values():
            if p.user_id == user_id and p.plan_date == plan_date:
                return p
        return None

    def get_daily_plan_by_id(self, plan_id: str) -> DailyPlan | None:
        return self._plans.get(plan_id)

    def create_session(self, *, user_id: str, daily_plan_id: str) -> SessionRecord:
        from app.domains.training.models import new_id
        session = SessionRecord(
            id=new_id("session"), user_id=user_id, daily_plan_id=daily_plan_id,
            status="active", started_at=datetime.now(timezone.utc),
        )
        self._sessions[session.id] = session
        return session

    def get_session(self, *, session_id: str, user_id: str) -> SessionRecord | None:
        s = self._sessions.get(session_id)
        if s and s.user_id == user_id:
            return s
        return None

    def latest_session_for_plan(self, *, user_id: str, daily_plan_id: str) -> SessionRecord | None:
        matching = [s for s in self._sessions.values() if s.user_id == user_id and s.daily_plan_id == daily_plan_id]
        return max(matching, key=lambda s: s.started_at) if matching else None

    def interrupt_session(self, session: SessionRecord) -> SessionRecord:
        if session.status == "active":
            session.status = "interrupted"
        return session

    def resume_session(self, session: SessionRecord) -> SessionRecord:
        if session.status == "interrupted":
            session.status = "active"
        return session

    def add_task_run(self, *, session: SessionRecord, task_slug: str, task_version: str) -> TaskRunRecord:
        if session.status != "active":
            raise SessionNotActive(session.id, session.status)
        require_task_in_daily_plan(
            self.get_daily_plan_by_id(session.daily_plan_id), task_slug
        )
        if any(run.task_slug == task_slug for run in session.task_runs):
            raise TaskRunConflict(session.id, task_slug)
        from app.domains.training.models import new_id
        run = TaskRunRecord(
            id=new_id("task_run"), task_slug=task_slug,
            task_version=task_version, started_at=datetime.now(timezone.utc),
        )
        session.task_runs.append(run)
        return run

    def complete_task_run(self, *, session: SessionRecord, task_run_id: str) -> TaskRunRecord | None:
        if session.status != "active":
            raise SessionNotActive(session.id, session.status)
        run = next((r for r in session.task_runs if r.id == task_run_id), None)
        if not run or run.completed_at is not None:
            return run
        if not run.trials:
            raise TrainingIntegrityError(
                code="task_run_has_no_trials",
                message="Task run must contain at least one trial before completion",
                details={"task_run_id": task_run_id},
            )
        run.completed_at = datetime.now(timezone.utc)
        return run

    def add_trials(self, *, session: SessionRecord, task_run_id: str, trials: list[TrialRecord]) -> int:
        if session.status != "active":
            raise SessionNotActive(session.id, session.status)
        run = next((r for r in session.task_runs if r.id == task_run_id), None)
        if not run:
            return 0
        existing = {t.trial_index for t in run.trials}
        for t in trials:
            if t.trial_index in existing:
                raise TrialIndexConflict(task_run_id, t.trial_index)
            existing.add(t.trial_index)
        run.trials.extend(trials)
        return len(trials)

    def complete_session(self, session: SessionRecord) -> SessionRecord:
        if session.status == "completed":
            return session
        validate_session_completion(
            session, self.get_daily_plan_by_id(session.daily_plan_id)
        )
        session.status = "completed"
        session.completed_at = datetime.now(timezone.utc)
        return session

    def completed_sessions_for_user(self, user_id: str) -> list[SessionRecord]:
        return [s for s in self._sessions.values() if s.user_id == user_id and s.status == "completed"]

    def sessions_with_completed_task_runs_for_user(
        self, user_id: str
    ) -> list[SessionRecord]:
        return [
            session
            for session in self._sessions.values()
            if session.user_id == user_id
            and any(run.completed_at is not None for run in session.task_runs)
        ]

    def sessions_for_user(self, user_id: str) -> list[SessionRecord]:
        return [s for s in self._sessions.values() if s.user_id == user_id]

    def save_difficulty_snapshot(self, *, user_id: str, task_slug: str, level: int, policy_version: str) -> None:
        if user_id not in self._difficulty:
            self._difficulty[user_id] = {}
        self._difficulty[user_id][task_slug] = level

    def get_difficulty_level(self, *, user_id: str, task_slug: str, default: int = 2) -> int:
        return self._difficulty.get(user_id, {}).get(task_slug, default)

    def delete_user(self, user_id: str) -> None:
        self._users.pop(user_id, None)
        self._sessions = {k: v for k, v in self._sessions.items() if v.user_id != user_id}
        self._baselines.pop(user_id, None)
        self._achievements.pop(user_id, None)
        self._reminders.pop(user_id, None)
        self._moods.pop(user_id, None)
        self._retention.pop(user_id, None)

    def create_export(self, user_id: str) -> dict[str, object]:
        sessions = self.completed_sessions_for_user(user_id)
        from app.domains.training.scoring import build_export
        user = self._users.get(user_id)
        return build_export(user, sessions)

    def grant_consent(self, *, user_id: str, viewer_user_id: str) -> str:
        if user_id not in self._consents:
            self._consents[user_id] = {}
        # Find the email for this viewer_user_id
        email = next((u.email for u in self._users.values() if u.id == viewer_user_id), viewer_user_id)
        self._consents[user_id][viewer_user_id] = email
        return f"consent_{user_id}_{viewer_user_id}"

    def revoke_consent(self, *, user_id: str, viewer_user_id: str) -> None:
        if user_id in self._consents:
            self._consents[user_id].pop(viewer_user_id, None)

    def has_consent(self, *, user_id: str, viewer_user_id: str) -> bool:
        viewers = self._consents.get(user_id, {})
        return viewer_user_id in viewers

    def list_outgoing_grants(self, user_id: str) -> list[dict[str, object]]:
        viewers = self._consents.get(user_id, {})
        return [{"viewer_user_id": v, "viewer_email": e, "status": "active"} for v, e in viewers.items()]

    def list_incoming_grants(self, user_id: str) -> list[dict[str, object]]:
        result = []
        # Find all users who have granted consent to this viewer
        for uid, viewers in self._consents.items():
            if user_id in viewers:
                viewer_email = viewers[user_id]
                # Find the user record for uid
                user_rec = next((u for u in self._users.values() if u.id == uid), None)
                result.append({"user_id": uid, "user_email": user_rec.email if user_rec else viewer_email, "status": "active"})
        return result

    def family_monthly_summary(self, user_id: str) -> dict[str, object]:
        from app.domains.training.scoring import build_family_summary
        return build_family_summary(user_id, self.completed_sessions_for_user(user_id))

    def generate_monthly_report(self, user_id: str, viewer_id: str) -> dict[str, object]:
        """Generate a JSON monthly report for family sharing (EPIC-13)."""
        from datetime import date, datetime, timezone
        from app.domains.training.scoring import build_family_summary
        sessions = self.completed_sessions_for_user(user_id)
        summary = build_family_summary(user_id, sessions)
        return {
            "user_id": user_id,
            "viewer_id": viewer_id,
            "generated_at": datetime.now(timezone.utc).isoformat(),
            "report_month": date.today().strftime("%Y-%m"),
            "completed_sessions": summary.get("completed_sessions", 0),
            "total_trials": summary.get("total_trials", 0),
            "overall_accuracy": summary.get("overall_accuracy"),
            "disclaimer": summary.get("disclaimer", ""),
            "trend": summary.get("trend", "insufficient_data"),
        }

    def write_audit(self, *, user_id: str | None, action: str, resource_type: str, resource_id: str | None) -> None:
        pass

    def create_refresh_token(self, *, user_id: str, jti: str, hashed_token: str, expires_at: datetime, device_info: str | None = None) -> str:
        return jti

    def revoke_refresh_token(self, *, jti: str) -> bool:
        return True

    def invalidate_user_tokens(self, *, user_id: str) -> None:
        pass

    def is_token_revoked(self, *, jti: str) -> bool:
        return False

    # EPIC-1: Baseline
    def run_baseline_assessment(self, *, user_id: str, results: list[BaselineTaskResult]) -> BaselineProfile:
        from app.domains.baseline.policy import BaselinePolicy
        policy = BaselinePolicy()
        profile = policy.compute_profile(user_id=user_id, results=results)
        self._baselines[user_id] = profile
        return profile

    def get_baseline_profile(self, user_id: str) -> BaselineProfile | None:
        return self._baselines.get(user_id)

    # EPIC-2: Gamification
    def get_streak(self, user_id: str) -> StreakInfo:
        sessions = self.completed_sessions_for_user(user_id)
        from app.domains.gamification.streak_engine import StreakEngine
        from app.infrastructure.telemetry.mongo import MongoTelemetry
        import mongomock
        mock_db = mongomock.MongoClient().db
        engine = StreakEngine(MongoTelemetry(mock_db))
        return engine.calculate_streak(user_id)

    def list_achievements(self, user_id: str) -> list[dict[str, object]]:
        return [
            {"id": a.id, "achievement_id": a.achievement_id,
             "unlocked_at": a.unlocked_at.isoformat(), "metadata": a.metadata}
            for a in self._achievements.get(user_id, [])
        ]

    def unlock_achievements(self, user_id: str, streak: StreakInfo, completed_sessions: int) -> list[UserAchievement]:
        from app.domains.gamification.streak_engine import StreakEngine
        from app.infrastructure.telemetry.mongo import MongoTelemetry
        import mongomock
        mock_db = mongomock.MongoClient().db
        engine = StreakEngine(MongoTelemetry(mock_db))
        new_achievements = engine.check_and_unlock(user_id, streak, completed_sessions)
        if user_id not in self._achievements:
            self._achievements[user_id] = []
        for a in new_achievements:
            if not any(ex.achievement_id == a.achievement_id for ex in self._achievements[user_id]):
                self._achievements[user_id].append(a)
        return new_achievements

    # EPIC-3: Reminders
    def get_reminder_preference(self, user_id: str) -> dict[str, object]:
        return self._reminders.get(user_id, {
            "enabled": False, "preferred_time": "09:00", "timezone": "UTC",
            "days_of_week": [1, 2, 3, 4, 5, 6, 7], "message_template": "该训练大脑啦！💪",
            "sound_enabled": True,
        })

    def update_reminder_preference(self, user_id: str, preference: dict[str, object]) -> dict[str, object]:
        self._reminders[user_id] = preference
        return preference

    # EPIC-10: Wellbeing
    def log_mood(self, user_id: str, entry: dict[str, object]) -> dict[str, object]:
        entry["id"] = f"mood_{user_id}_{len(self._moods.get(user_id, []))}"
        entry["created_at"] = datetime.now(timezone.utc).isoformat()
        if user_id not in self._moods:
            self._moods[user_id] = []
        self._moods[user_id].append(entry)
        return entry

    def get_mood_history(self, user_id: str, days: int = 30) -> list[dict[str, object]]:
        return self._moods.get(user_id, [])[-days:]

    # EPIC-12: Data retention
    def get_data_retention(self, user_id: str) -> dict[str, object]:
        return self._retention.get(user_id, {"user_id": user_id, "retention_days": 365, "auto_delete_after": None})

    def update_data_retention(self, user_id: str, days: int) -> dict[str, object]:
        from datetime import timedelta
        result = {"user_id": user_id, "retention_days": days,
                  "auto_delete_after": (datetime.now(timezone.utc) + timedelta(days=days)).isoformat()}
        self._retention[user_id] = result
        return result
