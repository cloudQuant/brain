from app.infrastructure.mongodb.indexes import mongo_index_specs
from app.infrastructure.mysql.models import Base


def test_mysql_metadata_contains_core_tables() -> None:
    expected_tables = {
        "users",
        "user_profiles",
        "task_catalog",
        "daily_plans",
        "daily_plan_items",
        "session_summaries",
        "difficulty_snapshots",
        "consent_grants",
        "family_viewers",
        "feature_flags",
        "content_claims",
        "export_jobs",
        "audit_logs",
    }

    assert expected_tables.issubset(set(Base.metadata.tables))


def test_mongodb_index_specs_cover_telemetry_collections() -> None:
    specs = mongo_index_specs()

    assert set(specs) == {
        "sessions",
        "task_runs",
        "trials",
        "difficulty_events",
        "client_events",
        "raw_imports",
    }
    assert ("user_id", 1) in specs["sessions"][0]["keys"]
    assert ("session_id", 1) in specs["trials"][0]["keys"]
