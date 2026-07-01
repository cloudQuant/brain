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
    assert len(plan_data["items"]) >= 4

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

    completed = client.post(f"/api/v1/sessions/{session_id}/complete", headers=headers)
    assert completed.status_code == 200
    assert completed.json()["data"]["status"] == "completed"
    assert completed.json()["data"]["accuracy"] == 1.0

    progress = client.get("/api/v1/progress/summary", headers=headers)
    assert progress.status_code == 200
    assert progress.json()["data"]["completed_sessions"] == 1
    assert progress.json()["data"]["brain_health_lite"]["disclaimer"].startswith(
        "仅用于个人趋势"
    )
