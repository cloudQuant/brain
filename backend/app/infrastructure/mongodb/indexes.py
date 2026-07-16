from __future__ import annotations


MongoIndexSpec = dict[str, object]


def mongo_index_specs() -> dict[str, list[MongoIndexSpec]]:
    return {
        "sessions": [
            {
                "keys": [("user_id", 1), ("started_at", -1)],
                "name": "idx_sessions_user_started",
            },
            {
                "keys": [("user_id", 1), ("status", 1)],
                "name": "idx_sessions_user_status",
            },
            {
                "keys": [("daily_plan_id", 1)],
                "name": "idx_sessions_daily_plan",
                "sparse": True,
            },
        ],
        "task_runs": [
            {
                "keys": [("session_id", 1), ("started_at", 1)],
                "name": "idx_task_runs_session_started",
            },
            {
                "keys": [("user_id", 1), ("task_slug", 1), ("started_at", -1)],
                "name": "idx_task_runs_user_task_started",
            },
        ],
        "trials": [
            {
                "keys": [("session_id", 1), ("task_run_id", 1), ("trial_index", 1)],
                "name": "uq_trials_run_index",
                "unique": True,
            },
            {
                "keys": [("user_id", 1), ("task_slug", 1), ("recorded_at", -1)],
                "name": "idx_trials_user_task_recorded",
            },
        ],
        "difficulty_events": [
            {
                "keys": [("user_id", 1), ("task_slug", 1), ("created_at", -1)],
                "name": "idx_difficulty_events_user_task_created",
            }
        ],
        "client_events": [
            {
                "keys": [("user_id", 1), ("created_at", -1)],
                "name": "idx_client_events_user_created",
            },
            {
                "keys": [("event_name", 1), ("created_at", -1)],
                "name": "idx_client_events_name_created",
            },
        ],
        "raw_imports": [
            {
                "keys": [("user_id", 1), ("source", 1), ("created_at", -1)],
                "name": "idx_raw_imports_user_source_created",
            }
        ],
    }
