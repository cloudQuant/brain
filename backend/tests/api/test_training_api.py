from datetime import UTC, datetime

from fastapi.testclient import TestClient

from app.main import create_app


def auth_headers(client: TestClient) -> dict[str, str]:
    response = client.post(
        "/api/v1/auth/register",
        json={
            "email": "alex@example.com",
            "password": "StrongPass123!",
            "display_name": "Alex",
            "birth_year": 1989,
        },
    )
    assert response.status_code == 201
    token = response.json()["data"]["access_token"]
    return {"Authorization": f"Bearer {token}"}


def test_api_returns_uniform_error_envelope() -> None:
    client = TestClient(create_app())

    response = client.get("/api/v1/daily-plans/today")

    assert response.status_code == 401
    assert set(response.json()) == {"error"}
    assert response.json()["error"]["code"] == "not_authenticated"


def test_training_session_happy_path() -> None:
    client = TestClient(create_app())
    headers = auth_headers(client)

    tasks = client.get("/api/v1/tasks", headers=headers)
    assert tasks.status_code == 200
    assert len(tasks.json()["data"]) >= 5

    plan = client.get("/api/v1/daily-plans/today", headers=headers)
    assert plan.status_code == 200
    plan_data = plan.json()["data"]
    assert 10 <= plan_data["estimated_minutes"] <= 15
    assert 3 <= len(plan_data["items"]) <= 4
    plan_data = client.put(
        "/api/v1/daily-plans/today",
        headers=headers,
        json={"selected_task_slugs": ["visual-n-back"]},
    ).json()["data"]

    session = client.post(
        "/api/v1/sessions",
        headers=headers,
        json={"daily_plan_id": plan_data["id"]},
    )
    assert session.status_code == 201
    session_id = session.json()["data"]["id"]

    task_run = client.post(
        f"/api/v1/sessions/{session_id}/task-runs",
        headers=headers,
        json={"task_slug": "visual-n-back", "task_version": "1.0.0"},
    )
    assert task_run.status_code == 201
    task_run_id = task_run.json()["data"]["id"]

    trials = client.post(
        f"/api/v1/sessions/{session_id}/task-runs/{task_run_id}/trials:batch",
        headers=headers,
        json={
            "trials": [
                {
                    "trial_index": 1,
                    "stimulus": {"position": 4, "target_type": "position"},
                    "response": {"key": "match"},
                    "correct": True,
                    "reaction_ms": 730,
                },
                {
                    "trial_index": 2,
                    "stimulus": {"position": 5, "target_type": "lure"},
                    "response": {"key": "none"},
                    "correct": True,
                    "reaction_ms": 810,
                },
            ]
        },
    )
    assert trials.status_code == 201
    assert trials.json()["data"]["accepted"] == 2

    task_completed = client.post(
        f"/api/v1/sessions/{session_id}/task-runs/{task_run_id}/complete",
        headers=headers,
    )
    assert task_completed.status_code == 200

    completed = client.post(f"/api/v1/sessions/{session_id}/complete", headers=headers)
    assert completed.status_code == 200
    assert completed.json()["data"]["status"] == "completed"
    assert completed.json()["data"]["accuracy"] == 1.0

    progress = client.get("/api/v1/progress/summary", headers=headers)
    assert progress.status_code == 200
    progress_data = progress.json()["data"]
    assert progress_data["completed_sessions"] == 1
    assert progress_data["brain_health_lite"]["disclaimer"].startswith(
        "仅用于个人趋势"
    )
    assert progress_data["task_results"] == [
        {
            "task_slug": "visual-n-back",
            "task_name": "Visual N-Back",
            "domain": "working_memory",
            "trial_count": 2,
            "correct_count": 2,
            "accuracy": 1.0,
            "median_reaction_ms": 770,
            "completed_at": progress_data["task_results"][0]["completed_at"],
        }
    ]


def test_progress_summary_includes_extended_task_results() -> None:
    client = TestClient(create_app())
    headers = auth_headers(client)
    plan = client.put(
        "/api/v1/daily-plans/today",
        headers=headers,
        json={"selected_task_slugs": ["digit-span"]},
    ).json()["data"]
    session = client.post(
        "/api/v1/sessions",
        headers=headers,
        json={"daily_plan_id": plan["id"]},
    ).json()["data"]
    task_run = client.post(
        f"/api/v1/sessions/{session['id']}/task-runs",
        headers=headers,
        json={"task_slug": "digit-span", "task_version": "1.0.0"},
    ).json()["data"]
    trials = client.post(
        f"/api/v1/sessions/{session['id']}/task-runs/{task_run['id']}/trials:batch",
        headers=headers,
        json={
            "trials": [
                {
                    "trial_index": 1,
                    "stimulus": {"sequence": [1, 4, 2]},
                    "response": {"sequence": [1, 4, 2]},
                    "correct": True,
                    "reaction_ms": 920,
                }
            ]
        },
    )
    assert trials.status_code == 201
    task_completed = client.post(
        f"/api/v1/sessions/{session['id']}/task-runs/{task_run['id']}/complete",
        headers=headers,
    )
    assert task_completed.status_code == 200
    completed = client.post(
        f"/api/v1/sessions/{session['id']}/complete", headers=headers
    )
    assert completed.status_code == 200

    response = client.get("/api/v1/progress/summary", headers=headers)

    assert response.status_code == 200
    [task_result] = response.json()["data"]["task_results"]
    assert task_result["task_slug"] == "digit-span"
    assert task_result["task_name"] == "数字跨度"
    assert task_result["domain"] == "working_memory"


def test_daily_plan_selection_accepts_a_distinct_known_subset() -> None:
    client = TestClient(create_app())
    headers = auth_headers(client)

    response = client.put(
        "/api/v1/daily-plans/today",
        headers=headers,
        json={"selected_task_slugs": ["decision-making", "delayed-recall"]},
    )

    assert response.status_code == 200
    plan = response.json()["data"]
    assert [item["task_slug"] for item in plan["items"]] == ["delayed-recall", "decision-making"]
    assert plan["estimated_minutes"] == 7
    assert plan["estimated_minutes"] == sum(item["estimated_minutes"] for item in plan["items"])
    assert plan["items"][0]["config"]["items"] == 6
    assert plan["items"][1]["config"]["trials"] == 6
    assert plan["items"][1]["config"]["time_limit_sec"] == 20
    assert {item["config"]["plan_policy_version"] for item in plan["items"]} == {"daily-rotation-v1"}


def test_daily_plan_selection_rejects_empty_duplicate_and_unknown_slugs() -> None:
    client = TestClient(create_app())
    headers = auth_headers(client)

    for selected_task_slugs in ([], ["visual-n-back", "visual-n-back"], ["not-a-task"]):
        response = client.put(
            "/api/v1/daily-plans/today",
            headers=headers,
            json={"selected_task_slugs": selected_task_slugs},
        )

        assert response.status_code == 422
        assert response.json()["error"]["code"] == "validation_error"


def test_daily_plan_selection_is_rejected_after_a_session_has_started() -> None:
    client = TestClient(create_app())
    headers = auth_headers(client)
    plan = client.get("/api/v1/daily-plans/today", headers=headers).json()["data"]
    started = client.post(
        "/api/v1/sessions",
        headers=headers,
        json={"daily_plan_id": plan["id"]},
    )
    assert started.status_code == 201

    response = client.put(
        "/api/v1/daily-plans/today",
        headers=headers,
        json={"selected_task_slugs": ["stroop"]},
    )

    assert response.status_code == 409
    assert response.json()["error"]["code"] == "daily_plan_already_started"


def test_old_policy_plan_with_a_started_session_is_frozen() -> None:
    client = TestClient(create_app())
    headers = auth_headers(client)
    initial = client.get("/api/v1/daily-plans/today", headers=headers).json()["data"]
    started = client.post(
        "/api/v1/sessions",
        headers=headers,
        json={"daily_plan_id": initial["id"]},
    )
    assert started.status_code == 201

    stored = client.app.state.store.get_daily_plan_by_id(initial["id"])
    assert stored is not None
    for item in stored.items:
        item.config["plan_policy_version"] = "legacy-policy"
    frozen_items = [
        {
            **item,
            "config": {**item["config"], "plan_policy_version": "legacy-policy"},
        }
        for item in initial["items"]
    ]

    response = client.get("/api/v1/daily-plans/today", headers=headers)

    assert response.status_code == 200
    assert response.json()["data"]["id"] == initial["id"]
    assert response.json()["data"]["items"] == frozen_items


def test_old_policy_plan_without_a_session_is_regenerated() -> None:
    client = TestClient(create_app())
    headers = auth_headers(client)
    initial = client.get("/api/v1/daily-plans/today", headers=headers).json()["data"]
    initial_item_ids = [item["id"] for item in initial["items"]]

    stored = client.app.state.store.get_daily_plan_by_id(initial["id"])
    assert stored is not None
    for item in stored.items:
        item.config["plan_policy_version"] = "legacy-policy"

    response = client.get("/api/v1/daily-plans/today", headers=headers)

    assert response.status_code == 200
    regenerated = response.json()["data"]
    assert regenerated["id"] == initial["id"]
    assert [item["id"] for item in regenerated["items"]] != initial_item_ids
    assert {
        item["config"]["plan_policy_version"] for item in regenerated["items"]
    } == {"daily-rotation-v1"}


def test_calendar_includes_completed_run_from_interrupted_session() -> None:
    client = TestClient(create_app())
    headers = auth_headers(client)
    plan = client.get("/api/v1/daily-plans/today", headers=headers).json()["data"]
    session = client.post(
        "/api/v1/sessions", headers=headers, json={"daily_plan_id": plan["id"]}
    ).json()["data"]
    run = client.post(
        f"/api/v1/sessions/{session['id']}/task-runs",
        headers=headers,
        json={"task_slug": "stroop", "task_version": "1.0.0"},
    ).json()["data"]
    trials = client.post(
        f"/api/v1/sessions/{session['id']}/task-runs/{run['id']}/trials:batch",
        headers=headers,
        json={"trials": [{
            "trial_index": 1,
            "stimulus": {"word": "red"},
            "response": {"key": "red"},
            "correct": True,
            "reaction_ms": 700,
        }]},
    )
    assert trials.status_code == 201
    completed = client.post(
        f"/api/v1/sessions/{session['id']}/task-runs/{run['id']}/complete", headers=headers
    )
    assert completed.status_code == 200
    interrupted = client.patch(
        f"/api/v1/sessions/{session['id']}", headers=headers, json={"status": "interrupted"}
    )
    assert interrupted.status_code == 200

    now = datetime.now(UTC)
    response = client.get(
        f"/api/v1/progress/calendar?month={now:%Y-%m}",
        headers=headers,
    )

    assert response.status_code == 200
    assert response.json()["data"] == {
        "month": f"{now:%Y-%m}",
        "days": [{
            "date": f"{now:%Y-%m-%d}",
            "completed_task_slugs": ["stroop"],
            "completed_count": 1,
        }],
    }


def test_progress_uses_completed_runs_from_interrupted_sessions_only() -> None:
    client = TestClient(create_app())
    headers = auth_headers(client)
    plan = client.put(
        "/api/v1/daily-plans/today",
        headers=headers,
        json={"selected_task_slugs": ["visual-n-back", "stroop"]},
    ).json()["data"]
    session = client.post(
        "/api/v1/sessions", headers=headers, json={"daily_plan_id": plan["id"]}
    ).json()["data"]
    completed_run = client.post(
        f"/api/v1/sessions/{session['id']}/task-runs",
        headers=headers,
        json={"task_slug": "visual-n-back", "task_version": "1.0.0"},
    ).json()["data"]
    trials = client.post(
        f"/api/v1/sessions/{session['id']}/task-runs/{completed_run['id']}/trials:batch",
        headers=headers,
        json={"trials": [{
            "trial_index": 1,
            "stimulus": {"position": 4},
            "response": {"key": "match"},
            "correct": True,
            "reaction_ms": 700,
        }]},
    )
    assert trials.status_code == 201
    assert client.post(
        f"/api/v1/sessions/{session['id']}/task-runs/{completed_run['id']}/complete",
        headers=headers,
    ).status_code == 200
    unfinished_run = client.post(
        f"/api/v1/sessions/{session['id']}/task-runs",
        headers=headers,
        json={"task_slug": "stroop", "task_version": "1.0.0"},
    )
    assert unfinished_run.status_code == 201
    assert client.patch(
        f"/api/v1/sessions/{session['id']}",
        headers=headers,
        json={"status": "interrupted"},
    ).status_code == 200

    response = client.get("/api/v1/progress/summary", headers=headers)

    assert response.status_code == 200
    progress = response.json()["data"]
    assert progress["completed_sessions"] == 0
    assert progress["trial_count"] == 0
    assert [row["task_slug"] for row in progress["task_results"]] == ["visual-n-back"]
    domains = {row["domain"]: row for row in progress["domains"]}
    assert domains["working_memory"]["trial_count"] == 1
    assert domains["attention_control"]["trial_count"] == 0


def test_brain_age_route_is_absent_from_openapi_and_returns_404() -> None:
    client = TestClient(create_app())
    headers = auth_headers(client)

    schema = client.get("/openapi.json").json()
    response = client.get("/api/v1/progress/brain-age", headers=headers)

    assert "/api/v1/progress/brain-age" not in schema["paths"]
    assert response.status_code == 404
    assert response.json()["error"]["code"] == "not_found"


def test_calendar_rejects_invalid_month_and_utc_offset() -> None:
    client = TestClient(create_app())
    headers = auth_headers(client)

    for query in ("month=2026-13", "month=2026-7", "month=2026-00", "month=2026-07&utc_offset_minutes=841", "month=2026-07&utc_offset_minutes=-841"):
        response = client.get(f"/api/v1/progress/calendar?{query}", headers=headers)
        assert response.status_code == 422
        assert response.json()["error"]["code"] == "validation_error"


def test_calendar_rejects_invalid_iana_timezone_and_timezone_length() -> None:
    client = TestClient(create_app())
    headers = auth_headers(client)

    for timezone_name in ("Mars/Olympus_Mons", "", "x" * 65):
        response = client.get(
            "/api/v1/progress/calendar",
            headers=headers,
            params={
                "month": "2026-07",
                "timezone": timezone_name,
                "utc_offset_minutes": 0,
            },
        )

        assert response.status_code == 422
        assert response.json()["error"]["code"] == "validation_error"
