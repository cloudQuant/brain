from app.infrastructure.mysql.seeds import content_claim_seed_rows, feature_flag_seed_rows, task_seed_rows


def test_task_seed_rows_mirror_core_catalog() -> None:
    rows = task_seed_rows()

    assert {row["slug"] for row in rows} >= {
        "visual-n-back",
        "stroop",
        "schulte-table",
        "visual-search",
        "delayed-recall",
    }
    assert all(row["status"] == "stable" for row in rows)
    assert all(row["metadata_json"]["disclaimer"] for row in rows)


def test_seed_rows_include_claims_and_open_source_flags() -> None:
    flags = feature_flag_seed_rows()
    claims = content_claim_seed_rows()

    assert {"premium_coaching", "family_summary"} <= {row["key"] for row in flags}
    assert any(row["claim_key"] == "brain_health_lite_disclaimer" for row in claims)
