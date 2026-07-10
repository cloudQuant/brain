from __future__ import annotations

from datetime import date, datetime
from uuid import uuid4

from sqlalchemy import create_engine, delete, select
from sqlalchemy.orm import Session, sessionmaker

from app.domains.training.models import DailyPlan, DailyPlanItem, new_id
from app.domains.users.models import UserRecord
from app.infrastructure.mysql.models import (
    AuditLog,
    Base,
    ConsentGrant,
    DailyPlan as DailyPlanModel,
    DailyPlanItem as DailyPlanItemModel,
    DifficultySnapshot,
    SessionSummary,
    User,
    UserProfile,
)

DEFAULT_PREFERENCES: dict[str, object] = {
    "font_scale": 1.0,
    "sound_enabled": True,
    "reduced_motion": False,
    "training_pace": "normal",
    "light_mode": False,
}


class SqlAlchemyRelational:
    """Relational business-truth persistence (AD-1: MySQL owns relational).

    Works on SQLite (tests) and MySQL (prod) via the injected engine URL.
    """

    def __init__(self, engine: object) -> None:
        self._engine = engine
        self._sessionmaker = sessionmaker(bind=engine)

    @classmethod
    def for_url(cls, url: str) -> "SqlAlchemyRelational":
        engine = create_engine(url, pool_pre_ping=True)
        Base.metadata.create_all(engine)
        return cls(engine)

    def create_user(
        self,
        *,
        email: str,
        password_hash: str,
        display_name: str,
        birth_year: int | None,
    ) -> UserRecord:
        normalized = email.strip().lower()
        user_id = f"user_{uuid4().hex}"
        with self._sessionmaker() as session:
            existing = session.scalar(select(User).where(User.email == normalized))
            if existing:
                raise ValueError("email_taken")
            session.add(
                User(id=user_id, email=normalized, password_hash=password_hash, status="active")
            )
            session.add(
                UserProfile(
                    user_id=user_id,
                    display_name=display_name.strip() or normalized.split("@")[0],
                    birth_year=birth_year,
                    preferences_json=dict(DEFAULT_PREFERENCES),
                    baseline_status="not_started",
                )
            )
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
            id=user.id,
            email=user.email,
            password_hash=user.password_hash,
            display_name=profile.display_name if profile else "",
            birth_year=profile.birth_year if profile else None,
            preferences=dict(profile.preferences_json) if profile else dict(DEFAULT_PREFERENCES),
            status=user.status,
            created_at=user.created_at or datetime.utcnow(),
        )

    def save_daily_plan(self, plan: DailyPlan) -> DailyPlan:
        with self._sessionmaker() as session:
            existing = session.get(DailyPlanModel, plan.id)
            if existing:
                existing.status = plan.status
                existing.estimated_minutes = plan.estimated_minutes
                session.execute(delete(DailyPlanItemModel).where(DailyPlanItemModel.plan_id == plan.id))
            else:
                session.add(
                    DailyPlanModel(
                        id=plan.id,
                        user_id=plan.user_id,
                        plan_date=plan.plan_date,
                        status=plan.status,
                        estimated_minutes=plan.estimated_minutes,
                    )
                )
            for item in plan.items:
                session.add(
                    DailyPlanItemModel(
                        id=item.id,
                        plan_id=plan.id,
                        task_slug=item.task_slug,
                        task_version=item.task_version,
                        sequence=item.sequence,
                        domain=item.domain,
                        estimated_minutes=item.estimated_minutes,
                        config_json=item.config,
                    )
                )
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
        items = (
            session.scalars(
                select(DailyPlanItemModel)
                .where(DailyPlanItemModel.plan_id == model.id)
                .order_by(DailyPlanItemModel.sequence)
            ).all()
        )
        return DailyPlan(
            id=model.id,
            user_id=model.user_id,
            plan_date=model.plan_date,
            status=model.status,
            estimated_minutes=model.estimated_minutes,
            items=[
                DailyPlanItem(
                    id=item.id,
                    sequence=item.sequence,
                    task_slug=item.task_slug,
                    task_version=item.task_version,
                    domain=item.domain,
                    estimated_minutes=item.estimated_minutes,
                    config=dict(item.config_json),
                )
                for item in items
            ],
        )

    def upsert_session_summary(
        self,
        *,
        user_id: str,
        daily_plan_id: str | None,
        mongo_session_id: str,
        started_at: datetime,
        completed_at: datetime | None,
        status: str,
        total_minutes: int,
        accuracy: float | None,
    ) -> None:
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
                session.add(
                    SessionSummary(
                        id=new_id("summary"),
                        user_id=user_id,
                        daily_plan_id=daily_plan_id,
                        mongo_session_id=mongo_session_id,
                        started_at=started_at,
                        completed_at=completed_at,
                        status=status,
                        total_minutes=total_minutes,
                        accuracy=accuracy,
                    )
                )
            session.commit()

    def save_difficulty_snapshot(
        self,
        *,
        user_id: str,
        task_slug: str,
        level: int,
        policy_version: str,
    ) -> None:
        with self._sessionmaker() as session:
            existing = session.scalar(
                select(DifficultySnapshot).where(
                    DifficultySnapshot.user_id == user_id,
                    DifficultySnapshot.task_slug == task_slug,
                )
            )
            if existing:
                existing.level = level
                existing.policy_version = policy_version
            else:
                session.add(
                    DifficultySnapshot(
                        id=new_id("snapshot"),
                        user_id=user_id,
                        task_slug=task_slug,
                        level=level,
                        policy_version=policy_version,
                    )
                )
            session.commit()

    def get_difficulty_level(self, *, user_id: str, task_slug: str, default: int = 2) -> int:
        with self._sessionmaker() as session:
            snapshot = session.scalar(
                select(DifficultySnapshot).where(
                    DifficultySnapshot.user_id == user_id,
                    DifficultySnapshot.task_slug == task_slug,
                )
            )
            return snapshot.level if snapshot else default

    def delete_user(self, user_id: str) -> None:
        # The User row cascades (ON DELETE CASCADE) to profile, plans, summaries,
        # difficulty, consent, family, export jobs; audit logs are anonymized.
        with self._sessionmaker() as session:
            session.execute(delete(User).where(User.id == user_id))
            session.commit()

    def grant_consent(self, *, user_id: str, viewer_user_id: str) -> str:
        with self._sessionmaker() as session:
            existing = session.scalar(
                select(ConsentGrant).where(
                    ConsentGrant.user_id == user_id,
                    ConsentGrant.viewer_user_id == viewer_user_id,
                )
            )
            if not existing:
                session.add(
                    ConsentGrant(
                        id=new_id("consent"),
                        user_id=user_id,
                        viewer_user_id=viewer_user_id,
                        scope="monthly_summary",
                        status="active",
                    )
                )
                session.commit()
            return f"consent_{user_id}_{viewer_user_id}"

    def revoke_consent(self, *, user_id: str, viewer_user_id: str) -> None:
        with self._sessionmaker() as session:
            session.execute(
                delete(ConsentGrant).where(
                    ConsentGrant.user_id == user_id,
                    ConsentGrant.viewer_user_id == viewer_user_id,
                )
            )
            session.commit()

    def has_consent(self, *, user_id: str, viewer_user_id: str) -> bool:
        with self._sessionmaker() as session:
            grant = session.scalar(
                select(ConsentGrant).where(
                    ConsentGrant.user_id == user_id,
                    ConsentGrant.viewer_user_id == viewer_user_id,
                    ConsentGrant.status == "active",
                )
            )
            return grant is not None

    def list_outgoing_grants(self, user_id: str) -> list[dict[str, object]]:
        with self._sessionmaker() as session:
            grants = session.scalars(
                select(ConsentGrant).where(
                    ConsentGrant.user_id == user_id, ConsentGrant.status == "active"
                )
            ).all()
            result: list[dict[str, object]] = []
            for grant in grants:
                viewer = session.get(User, grant.viewer_user_id)
                result.append(
                    {
                        "viewer_user_id": grant.viewer_user_id,
                        "viewer_email": viewer.email if viewer else None,
                        "status": grant.status,
                    }
                )
            return result

    def list_incoming_grants(self, user_id: str) -> list[dict[str, object]]:
        with self._sessionmaker() as session:
            grants = session.scalars(
                select(ConsentGrant).where(
                    ConsentGrant.viewer_user_id == user_id, ConsentGrant.status == "active"
                )
            ).all()
            result: list[dict[str, object]] = []
            for grant in grants:
                owner = session.get(User, grant.user_id)
                result.append(
                    {
                        "user_id": grant.user_id,
                        "user_email": owner.email if owner else None,
                        "status": grant.status,
                    }
                )
            return result

    def write_audit(
        self,
        *,
        user_id: str | None,
        action: str,
        resource_type: str,
        resource_id: str | None,
    ) -> None:
        with self._sessionmaker() as session:
            session.add(
                AuditLog(
                    id=new_id("audit"),
                    user_id=user_id,
                    action=action,
                    resource_type=resource_type,
                    resource_id=resource_id,
                    metadata_json={},
                )
            )
            session.commit()
