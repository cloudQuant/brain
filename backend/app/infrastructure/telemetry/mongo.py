from __future__ import annotations

from datetime import UTC, datetime

from app.domains.training.models import SessionRecord, TaskRunRecord, TrialRecord, new_id
from app.domains.training.telemetry import Telemetry


class MongoTelemetry(Telemetry):
    """MongoDB-backed telemetry (AD-2). Stores sessions with embedded task runs.

    Uses pymongo (sync) so it composes cleanly with the sync route handlers.
    Tests pass a mongomock database; production passes a real motor-free
    pymongo database.
    """

    def __init__(self, database: object) -> None:
        self._sessions = database["sessions"]
        # Ensure baseline_events collection exists
        if "baseline_events" not in database.list_collection_names():
            database.create_collection("baseline_events")

    def create_session(self, *, user_id: str, daily_plan_id: str) -> SessionRecord:
        session = SessionRecord(
            id=new_id("session"), user_id=user_id, daily_plan_id=daily_plan_id,
            status="active", started_at=datetime.now(UTC),
        )
        self._sessions.insert_one(self._to_doc(session))
        return session

    def get_session(self, *, session_id: str, user_id: str) -> SessionRecord | None:
        doc = self._sessions.find_one({"_id": session_id, "user_id": user_id})
        return self._from_doc(doc) if doc else None

    def save_session(self, session: SessionRecord) -> None:
        self._sessions.replace_one({"_id": session.id}, self._to_doc(session), upsert=True)

    def latest_session_for_plan(self, *, user_id: str, daily_plan_id: str) -> SessionRecord | None:
        doc = self._sessions.find_one(
            {"user_id": user_id, "daily_plan_id": daily_plan_id},
            sort=[("started_at", -1)],
        )
        return self._from_doc(doc) if doc else None

    def completed_sessions_for_user(self, user_id: str) -> list[SessionRecord]:
        docs = self._sessions.find({"user_id": user_id, "status": "completed"})
        return [self._from_doc(doc) for doc in docs]

    def sessions_with_completed_task_runs_for_user(
        self, user_id: str
    ) -> list[SessionRecord]:
        docs = self._sessions.find({
            "user_id": user_id,
            "task_runs": {"$elemMatch": {"completed_at": {"$ne": None}}},
        })
        return [self._from_doc(doc) for doc in docs]

    def sessions_for_user(self, user_id: str) -> list[SessionRecord]:
        docs = self._sessions.find(
            {"user_id": user_id},
            {"task_runs.trials": 0},
        )
        return [self._from_doc(doc) for doc in docs]

    def delete_sessions_for_user(self, user_id: str) -> None:
        self._sessions.delete_many({"user_id": user_id})

    def record_baseline_event(
        self, *, user_id: str, task_slug: str, accuracy: float, reaction_ms: int | None
    ) -> None:
        """Record a baseline assessment event (EPIC-1)."""
        self._sessions.database["baseline_events"].insert_one({
            "user_id": user_id,
            "task_slug": task_slug,
            "accuracy": accuracy,
            "reaction_ms": reaction_ms,
            "recorded_at": datetime.now(UTC),
        })

    @staticmethod
    def _to_doc(session: SessionRecord) -> dict[str, object]:
        return {
            "_id": session.id, "user_id": session.user_id,
            "daily_plan_id": session.daily_plan_id, "status": session.status,
            "started_at": session.started_at, "completed_at": session.completed_at,
            "task_runs": [
                {
                    "id": run.id, "task_slug": run.task_slug,
                    "task_version": run.task_version,
                    "started_at": run.started_at,
                    "completed_at": run.completed_at,
                    "trials": [
                        {
                            "trial_index": trial.trial_index,
                            "stimulus": trial.stimulus,
                            "response": trial.response,
                            "correct": trial.correct,
                            "reaction_ms": trial.reaction_ms,
                        }
                        for trial in run.trials
                    ],
                }
                for run in session.task_runs
            ],
        }

    @staticmethod
    def _from_doc(doc: dict[str, object]) -> SessionRecord:
        task_runs: list[TaskRunRecord] = []
        for run_doc in doc.get("task_runs", []) or []:
            trials = [
                TrialRecord(
                    trial_index=trial_doc["trial_index"],
                    stimulus=trial_doc["stimulus"],
                    response=trial_doc["response"],
                    correct=trial_doc["correct"],
                    reaction_ms=trial_doc.get("reaction_ms"),
                )
                for trial_doc in (run_doc.get("trials") or [])
            ]
            task_runs.append(
                TaskRunRecord(
                    id=run_doc["id"], task_slug=run_doc["task_slug"],
                    task_version=run_doc["task_version"],
                    started_at=run_doc["started_at"],
                    completed_at=run_doc.get("completed_at"),
                    trials=trials,
                )
            )
        return SessionRecord(
            id=doc["_id"], user_id=doc["user_id"],
            daily_plan_id=doc["daily_plan_id"], status=doc["status"],
            started_at=doc["started_at"], completed_at=doc.get("completed_at"),
            task_runs=task_runs,
        )
