from app.domains.gamification.seed import ACHIEVEMENT_DEFINITIONS
from app.domains.tasks.catalog import ALL_TASKS
from app.infrastructure.mysql.seeds import (
    achievement_seed_rows,
    content_claim_seed_rows,
    feature_flag_seed_rows,
    task_seed_rows,
)


def test_task_seed_rows_mirror_full_fourteen_task_catalog() -> None:
    rows = task_seed_rows()

    assert len(rows) == 14
    assert {row["slug"] for row in rows} == {task.slug for task in ALL_TASKS}
    assert {row["status"] for row in rows} == {"stable", "experimental"}
    assert all(row["metadata_json"]["disclaimer"] for row in rows)


def test_seed_rows_include_claims_and_open_source_flags() -> None:
    flags = feature_flag_seed_rows()
    claims = content_claim_seed_rows()

    assert {"premium_coaching", "family_summary"} <= {row["key"] for row in flags}
    assert any(row["claim_key"] == "brain_health_lite_disclaimer" for row in claims)


def test_achievement_seed_rows_cover_every_canonical_definition() -> None:
    rows = achievement_seed_rows()

    assert {row["id"] for row in rows} == {
        definition.id for definition in ACHIEVEMENT_DEFINITIONS
    }
    assert all(row["title"] and row["description"] for row in rows)
    assert all(isinstance(row["criteria_json"], dict) for row in rows)
