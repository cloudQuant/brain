from __future__ import annotations

from datetime import UTC, date, datetime
from uuid import uuid4

from sqlalchemy import create_engine, delete, select, text
from sqlalchemy.orm import Session, sessionmaker

from app.domains.baseline.models import BaselineProfile as BaselineProfileDomain
from app.domains.gamification.models import UserAchievement as UserAchievementDomain
from app.domains.training.models import DailyPlan, DailyPlanItem, new_id
from app.domains.users.models import UserRecord
from app.infrastructure.mysql.models import (
    AuditLog,
    Base,
    ConsentGrant,
    DifficultySnapshot,
    ExportJob,
    RefreshToken,
    SessionSummary,
    User,
    UserProfile,
)
from app.infrastructure.mysql.models import (
    BaselineProfile as BaselineProfileModel,
)
from app.infrastructure.mysql.models import (
    DailyPlan as DailyPlanModel,
)
from app.infrastructure.mysql.models import (
    DailyPlanItem as DailyPlanItemModel,
)
from app.infrastructure.mysql.models import (
    UserAchievement as UserAchievementModel,
)

DEFAULT_PREFERENCES: dict[str, object] = {
    "font_scale": 1.0, "sound_enabled": True, "reduced_motion": False,
    "training_pace": "normal", "light_mode": False,
}


class SqlAlchemyRelational:
    """Relational business-truth persistence (AD-1: MySQL owns relational)."""

    def __init__(self, engine: object) -> None:
        self._engine = engine
        self._sessionmaker = sessionmaker(bind=engine)

    def close(self) -> None:
        dispose = getattr(self._engine, "dispose", None)
        if callable(dispose):
            dispose()

    @classmethod
    def for_url(
        cls, url: str, *, create_schema: bool = False
    ) -> SqlAlchemyRelational:
        engine = create_engine(
            url, pool_pre_ping=True, pool_size=20, max_overflow=10,
            pool_recycle=3600,
        )
        if create_schema:
            Base.metadata.create_all(engine)
        return cls(engine)

    def create_user(
        self, *, email: str, password_hash: str, display_name: str, birth_year: int | None
    ) -> UserRecord:
        normalized = email.strip().lower()
        user_id = f"user_{uuid4().hex}"
        with self._sessionmaker() as session:
            existing = session.scalar(select(User).where(User.email == normalized))
            if existing:
                raise ValueError("email_taken")
            session.add(User(id=user_id, email=normalized, password_hash=password_hash, status="active"))
            session.add(UserProfile(
                user_id=user_id, display_name=display_name.strip() or normalized.split("@")[0],
                birth_year=birth_year, preferences_json=dict(DEFAULT_PREFERENCES),
                baseline_status="not_started",
            ))
            session.commit()
            record = self._user_record(session, user_id)
        assert record is not None
        return record

    def get_user(self, user_id: str) -> UserRecord | None:
        with self._sessionmaker() as session:
            return self._user_record(session, user_id)

    def get_user_by_email(self, email: str) -> UserRecord | None:
        with self._sessionmaker() as session:
            user = session.scalar(select(User).where(User.email == email.strip().lower()))
            return self._user_record(session, user.id) if user else None

    @staticmethod
    def _user_record(session: Session, user_id: str) -> UserRecord | None:
        user = session.get(User, user_id)
        if not user:
            return None
        profile = session.get(UserProfile, user_id)
        return UserRecord(
            id=user.id, email=user.email, password_hash=user.password_hash,
            display_name=profile.display_name if profile else "",
            birth_year=profile.birth_year if profile else None,
            preferences=dict(profile.preferences_json) if profile else dict(DEFAULT_PREFERENCES),
            status=user.status, created_at=user.created_at or datetime.utcnow(),
        )

    def save_daily_plan(self, plan: DailyPlan) -> DailyPlan:
        with self._sessionmaker() as session:
            existing = session.get(DailyPlanModel, plan.id)
            if existing:
                existing.status = plan.status
                existing.estimated_minutes = plan.estimated_minutes
                session.execute(delete(DailyPlanItemModel).where(DailyPlanItemModel.plan_id == plan.id))
            else:
                session.add(DailyPlanModel(
                    id=plan.id, user_id=plan.user_id, plan_date=plan.plan_date,
                    status=plan.status, estimated_minutes=plan.estimated_minutes,
                ))
            for item in plan.items:
                session.add(DailyPlanItemModel(
                    id=item.id, plan_id=plan.id, task_slug=item.task_slug,
                    task_version=item.task_version, sequence=item.sequence,
                    domain=item.domain, estimated_minutes=item.estimated_minutes,
                    config_json=item.config,
                ))
            session.commit()
        return plan

    def get_daily_plan(self, *, user_id: str, plan_date: date) -> DailyPlan | None:
        with self._sessionmaker() as session:
            model = session.scalar(
                select(DailyPlanModel).where(
                    DailyPlanModel.user_id == user_id, DailyPlanModel.plan_date == plan_date
                )
            )
            return self._plan_domain(session, model) if model else None

    def get_daily_plan_by_id(self, plan_id: str) -> DailyPlan | None:
        with self._sessionmaker() as session:
            model = session.get(DailyPlanModel, plan_id)
            return self._plan_domain(session, model) if model else None

    @staticmethod
    def _plan_domain(session: Session, model: DailyPlanModel) -> DailyPlan:
        items = session.scalars(
            select(DailyPlanItemModel).where(DailyPlanItemModel.plan_id == model.id)
            .order_by(DailyPlanItemModel.sequence)
        ).all()
        return DailyPlan(
            id=model.id, user_id=model.user_id, plan_date=model.plan_date,
            status=model.status, estimated_minutes=model.estimated_minutes,
            items=[
                DailyPlanItem(
                    id=item.id, sequence=item.sequence, task_slug=item.task_slug,
                    task_version=item.task_version, domain=item.domain,
                    estimated_minutes=item.estimated_minutes, config=dict(item.config_json),
                ) for item in items
            ],
        )

    def upsert_session_summary(self, *, user_id, daily_plan_id, mongo_session_id,
                                started_at, completed_at, status, total_minutes, accuracy) -> None:
        with self._sessionmaker() as session:
            existing = session.scalar(
                select(SessionSummary).where(SessionSummary.mongo_session_id == mongo_session_id)
            )
            if existing:
                existing.status = status
                existing.completed_at = completed_at
                existing.total_minutes = total_minutes
                existing.accuracy = accuracy
            else:
                session.add(SessionSummary(
                    id=new_id("summary"), user_id=user_id, daily_plan_id=daily_plan_id,
                    mongo_session_id=mongo_session_id, started_at=started_at,
                    completed_at=completed_at, status=status,
                    total_minutes=total_minutes, accuracy=accuracy,
                ))
            session.commit()

    def save_difficulty_snapshot(self, *, user_id, task_slug, level, policy_version) -> None:
        with self._sessionmaker() as session:
            existing = session.scalar(
                select(DifficultySnapshot).where(
                    DifficultySnapshot.user_id == user_id, DifficultySnapshot.task_slug == task_slug
                )
            )
            if existing:
                existing.level = level
                existing.policy_version = policy_version
            else:
                session.add(DifficultySnapshot(
                    id=new_id("snapshot"), user_id=user_id, task_slug=task_slug,
                    level=level, policy_version=policy_version,
                ))
            session.commit()

    def get_difficulty_level(self, *, user_id, task_slug, default=2) -> int:
        with self._sessionmaker() as session:
            snapshot = session.scalar(
                select(DifficultySnapshot).where(
                    DifficultySnapshot.user_id == user_id, DifficultySnapshot.task_slug == task_slug
                )
            )
            return snapshot.level if snapshot else default

    def delete_user(self, user_id: str) -> None:
        with self._sessionmaker() as session:
            session.execute(delete(User).where(User.id == user_id))
            session.commit()

    def grant_consent(self, *, user_id: str, viewer_user_id: str) -> str:
        with self._sessionmaker() as session:
            existing = session.scalar(
                select(ConsentGrant).where(
                    ConsentGrant.user_id == user_id, ConsentGrant.viewer_user_id == viewer_user_id
                )
            )
            if not existing:
                session.add(ConsentGrant(
                    id=new_id("consent"), user_id=user_id, viewer_user_id=viewer_user_id,
                    scope="monthly_summary", status="active",
                ))
                session.commit()
            return f"consent_{user_id}_{viewer_user_id}"

    def revoke_consent(self, *, user_id: str, viewer_user_id: str) -> None:
        with self._sessionmaker() as session:
            session.execute(
                delete(ConsentGrant).where(
                    ConsentGrant.user_id == user_id, ConsentGrant.viewer_user_id == viewer_user_id
                )
            )
            session.commit()

    def has_consent(self, *, user_id: str, viewer_user_id: str) -> bool:
        with self._sessionmaker() as session:
            grant = session.scalar(
                select(ConsentGrant).where(
                    ConsentGrant.user_id == user_id, ConsentGrant.viewer_user_id == viewer_user_id,
                    ConsentGrant.status == "active",
                )
            )
            return grant is not None

    def list_outgoing_grants(self, user_id: str) -> list[dict[str, object]]:
        with self._sessionmaker() as session:
            grants = session.scalars(
                select(ConsentGrant).where(ConsentGrant.user_id == user_id, ConsentGrant.status == "active")
            ).all()
            result: list[dict[str, object]] = []
            for grant in grants:
                viewer = session.get(User, grant.viewer_user_id)
                result.append({
                    "viewer_user_id": grant.viewer_user_id,
                    "viewer_email": viewer.email if viewer else None,
                    "status": grant.status,
                })
            return result

    def list_incoming_grants(self, user_id: str) -> list[dict[str, object]]:
        with self._sessionmaker() as session:
            grants = session.scalars(
                select(ConsentGrant).where(ConsentGrant.viewer_user_id == user_id, ConsentGrant.status == "active")
            ).all()
            result: list[dict[str, object]] = []
            for grant in grants:
                owner = session.get(User, grant.user_id)
                result.append({
                    "user_id": grant.user_id, "user_email": owner.email if owner else None,
                    "status": grant.status,
                })
            return result

    def write_audit(self, *, user_id: str | None, action: str, resource_type: str, resource_id: str | None) -> None:
        with self._sessionmaker() as session:
            session.add(AuditLog(
                id=new_id("audit"), user_id=user_id, action=action,
                resource_type=resource_type, resource_id=resource_id, metadata_json={},
            ))
            session.commit()

    def create_export_job(self, *, user_id: str, data: dict[str, object]) -> None:
        with self._sessionmaker() as session:
            job_id = new_id("export")
            expires_at = datetime.now(UTC).replace(year=datetime.now(UTC).year + 1)
            session.add(ExportJob(
                id=job_id, user_id=user_id, status="completed",
                file_url=None, expires_at=expires_at,
            ))
            session.commit()

    def create_refresh_token(self, *, user_id, jti, hashed_token, expires_at, device_info=None) -> str:
        with self._sessionmaker() as session:
            session.add(RefreshToken(
                id=new_id("rt"), user_id=user_id, jti=jti,
                hashed_token=hashed_token, expires_at=expires_at, device_info=device_info,
            ))
            session.commit()
        return jti

    def revoke_refresh_token(self, *, jti: str) -> bool:
        with self._sessionmaker() as session:
            token = session.scalar(select(RefreshToken).where(RefreshToken.jti == jti))
            if token and token.revoked_at is None:
                token.revoked_at = datetime.now(UTC)
                session.commit()
                return True
            return False

    def invalidate_user_tokens(self, *, user_id: str) -> None:
        with self._sessionmaker() as session:
            session.execute(
                text(
                    "UPDATE refresh_tokens SET revoked_at = :now "
                    "WHERE user_id = :uid AND revoked_at IS NULL"
                ),
                {"now": datetime.now(UTC), "uid": user_id},
            )
            session.commit()

    def is_token_revoked(self, *, jti: str) -> bool:
        with self._sessionmaker() as session:
            token = session.scalar(select(RefreshToken).where(RefreshToken.jti == jti))
            if not token:
                return True
            if token.revoked_at is not None:
                return True
            expires_at = token.expires_at
            if expires_at.tzinfo is None:
                expires_at = expires_at.replace(tzinfo=UTC)
            return expires_at < datetime.now(UTC)

    # EPIC-1: Baseline
    def save_baseline_profile(self, profile: BaselineProfileDomain) -> None:
        with self._sessionmaker() as session:
            existing = session.scalar(
                select(BaselineProfileModel).where(BaselineProfileModel.user_id == profile.user_id)
            )
            if existing:
                existing.assessed_at = profile.assessed_at
                existing.domain_scores = profile.domain_scores
                existing.baseline_status = profile.baseline_status
                existing.recommended_level = profile.recommended_level
                existing.self_report = profile.self_report
            else:
                session.add(BaselineProfileModel(
                    id=profile.id, user_id=profile.user_id,
                    assessed_at=profile.assessed_at,
                    domain_scores=profile.domain_scores,
                    baseline_status=profile.baseline_status,
                    recommended_level=profile.recommended_level,
                    self_report=profile.self_report,
                ))
            session.commit()

    def get_baseline_profile(self, user_id: str) -> BaselineProfileDomain | None:
        with self._sessionmaker() as session:
            model = session.scalar(
                select(BaselineProfileModel).where(BaselineProfileModel.user_id == user_id)
            )
            if not model:
                return None
            return BaselineProfileDomain(
                id=model.id, user_id=model.user_id,
                assessed_at=model.assessed_at,
                domain_scores=dict(model.domain_scores),
                baseline_status=model.baseline_status,
                recommended_level=dict(model.recommended_level),
                self_report=dict(model.self_report),
            )

    def update_baseline_status(self, user_id: str, status: str) -> None:
        with self._sessionmaker() as session:
            profile = session.scalar(
                select(UserProfile).where(UserProfile.user_id == user_id)
            )
            if profile:
                profile.baseline_status = status
                session.commit()

    # EPIC-2: Gamification
    def list_user_achievements(self, user_id: str) -> list[dict[str, object]]:
        with self._sessionmaker() as session:
            models = session.scalars(
                select(UserAchievementModel)
                .where(UserAchievementModel.user_id == user_id)
                .order_by(UserAchievementModel.unlocked_at.desc())
            ).all()
            return [
                {"id": m.id, "achievement_id": m.achievement_id,
                 "unlocked_at": m.unlocked_at.isoformat(),
                 "metadata": dict(m.metadata_json)}
                for m in models
            ]

    def unlock_achievements(
        self, user_id: str, achievements: list[UserAchievementDomain]
    ) -> None:
        if not achievements:
            return
        with self._sessionmaker() as session:
            for a in achievements:
                existing = session.scalar(
                    select(UserAchievementModel).where(
                        UserAchievementModel.user_id == user_id,
                        UserAchievementModel.achievement_id == a.achievement_id,
                    )
                )
                if not existing:
                    session.add(UserAchievementModel(
                        id=a.id, user_id=user_id, achievement_id=a.achievement_id,
                        unlocked_at=a.unlocked_at, metadata_json=a.metadata,
                    ))
            session.commit()

    # EPIC-3: Reminders
    def get_reminder_preference(self, user_id: str) -> dict[str, object]:
        with self._sessionmaker() as session:
            from app.infrastructure.mysql.models import (
                ReminderPreference as ReminderPreferenceModel,
            )
            model = session.scalar(
                select(ReminderPreferenceModel).where(
                    ReminderPreferenceModel.user_id == user_id
                )
            )
            if not model:
                return {"enabled": False, "preferred_time": "09:00", "timezone": "UTC",
                        "days_of_week": [1, 2, 3, 4, 5, 6, 7], "message_template": "该训练大脑啦！💪",  # noqa: RUF001
                        "sound_enabled": True}
            return {
                "enabled": bool(getattr(model, "enabled", False)),
                "preferred_time": model.preferred_time,
                "timezone": model.timezone,
                "days_of_week": model.days_of_week if isinstance(model.days_of_week, list) else [1, 2, 3, 4, 5, 6, 7],
                "message_template": model.message_template,
                "sound_enabled": bool(getattr(model, "sound_enabled", True)),
            }

    def update_reminder_preference(self, user_id: str, preference: dict[str, object]) -> dict[str, object]:
        with self._sessionmaker() as session:
            from app.infrastructure.mysql.models import (
                ReminderPreference as ReminderPreferenceModel,
            )
            model = session.scalar(
                select(ReminderPreferenceModel).where(
                    ReminderPreferenceModel.user_id == user_id
                )
            )
            if not model:
                model = ReminderPreferenceModel(user_id=user_id)
                session.add(model)
            model.enabled = bool(preference.get("enabled", False))
            model.preferred_time = str(preference.get("preferred_time", "09:00"))
            model.timezone = str(preference.get("timezone", "UTC"))
            model.days_of_week = preference.get("days_of_week", [1, 2, 3, 4, 5, 6, 7])
            model.message_template = str(
                preference.get("message_template", "该训练大脑啦！💪")  # noqa: RUF001
            )
            model.sound_enabled = bool(preference.get("sound_enabled", True))
            session.commit()
        return dict(preference)

    # EPIC-10: Wellbeing
    def log_mood(self, user_id: str, entry: dict[str, object]) -> dict[str, object]:
        with self._sessionmaker() as session:
            from app.infrastructure.mysql.models import MoodEntry as MoodEntryModel
            model = MoodEntryModel(
                id=new_id("mood"), user_id=user_id,
                mood_score=int(entry.get("mood_score", 3)),
                energy_level=int(entry.get("energy_level", 3)),
                stress_level=int(entry.get("stress_level", 3)),
                sleep_hours=float(entry["sleep_hours"]) if entry.get("sleep_hours") else None,
                sleep_quality=int(entry["sleep_quality"]) if entry.get("sleep_quality") else None,
                tags=entry.get("tags", []), note=entry.get("note"),
            )
            session.add(model)
            session.commit()
            return {"id": model.id, "logged_at": model.created_at.isoformat()}

    def get_mood_history(self, user_id: str, days: int = 30) -> list[dict[str, object]]:
        with self._sessionmaker() as session:
            from app.infrastructure.mysql.models import MoodEntry as MoodEntryModel
            models = session.scalars(
                select(MoodEntryModel)
                .where(MoodEntryModel.user_id == user_id)
                .order_by(MoodEntryModel.created_at.desc())
                .limit(days)
            ).all()
            return [
                {
                    "id": m.id, "mood_score": m.mood_score, "energy_level": m.energy_level,
                    "stress_level": m.stress_level, "sleep_hours": m.sleep_hours,
                    "sleep_quality": m.sleep_quality, "tags": m.tags, "note": m.note,
                    "created_at": m.created_at.isoformat(),
                } for m in models
            ]

    # EPIC-12: Data retention
    def get_data_retention(self, user_id: str) -> dict[str, object]:
        with self._sessionmaker() as session:
            from app.infrastructure.mysql.models import (
                DataRetention as DataRetentionModel,
            )
            model = session.scalar(
                select(DataRetentionModel).where(DataRetentionModel.user_id == user_id)
            )
            if not model:
                return {"user_id": user_id, "retention_days": 365, "auto_delete_after": None}
            return {
                "user_id": model.user_id, "retention_days": model.retention_days,
                "auto_delete_after": model.auto_delete_after.isoformat() if model.auto_delete_after else None,
            }

    def update_data_retention(self, user_id: str, days: int) -> dict[str, object]:
        with self._sessionmaker() as session:
            from datetime import timedelta

            from app.infrastructure.mysql.models import (
                DataRetention as DataRetentionModel,
            )
            model = session.scalar(
                select(DataRetentionModel).where(DataRetentionModel.user_id == user_id)
            )
            if not model:
                model = DataRetentionModel(user_id=user_id, retention_days=days)
                session.add(model)
            else:
                model.retention_days = days
            auto_delete = datetime.now(UTC) + timedelta(days=days)
            model.auto_delete_after = auto_delete
            session.commit()
            return {"user_id": user_id, "retention_days": days, "auto_delete_after": auto_delete.isoformat()}
