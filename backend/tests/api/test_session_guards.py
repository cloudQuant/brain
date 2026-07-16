from datetime import UTC, datetime

from fastapi.testclient import TestClient

from app.domains.training.models import TaskRunRecord, TrialRecord
from app.main import create_app


def _auth(client: TestClient, email: str = "guard@example.com") -> dict[str, str]:
    response = client.post(
        "/api/v1/auth/register",
        json={
            "email": email,
            "password": "StrongPass1",
            "display_name": "Guard",
            "birth_year": 1990,
        },
    )
    assert response.status_code == 201
    return {"Authorization": f"Bearer {response.json()['data']['access_token']}"}


def _today_session(
    client: TestClient,
    headers: dict[str, str],
    selected_task_slugs: list[str] | None = None,
) -> tuple[str, str]:
    plan = client.put(
        "/api/v1/daily-plans/today",
        headers=headers,
        json={"selected_task_slugs": selected_task_slugs or ["visual-n-back"]},
    ).json()["data"]
    session = client.post(
        "/api/v1/sessions", headers=headers, json={"daily_plan_id": plan["id"]}
    ).json()["data"]
    return plan["id"], session["id"]


def _task_run(
    client: TestClient, headers: dict[str, str], session_id: str, slug: str = "visual-n-back"
) -> str:
    return client.post(
        f"/api/v1/sessions/{session_id}/task-runs",
        headers=headers,
        json={"task_slug": slug, "task_version": "1.0.0"},
    ).json()["data"]["id"]


def _add_trials(client: TestClient, headers: dict[str, str], session_id: str, run_id: str, trials: list[dict]) -> int:
    return client.post(
        f"/api/v1/sessions/{session_id}/task-runs/{run_id}/trials:batch",
        headers=headers,
        json={"trials": trials},
    ).status_code


def _complete_task_run(
    client: TestClient, headers: dict[str, str], session_id: str, run_id: str
) -> None:
    response = client.post(
        f"/api/v1/sessions/{session_id}/task-runs/{run_id}/complete",
        headers=headers,
    )
    assert response.status_code == 200


def test_create_task_run_rejects_known_task_outside_selected_daily_plan() -> None:
    client = TestClient(create_app())
    headers = _auth(client, email="off-plan-run@example.com")
    _, session_id = _today_session(client, headers, ["visual-n-back"])

    response = client.post(
        f"/api/v1/sessions/{session_id}/task-runs",
        headers=headers,
        json={"task_slug": "stroop", "task_version": "1.0.0"},
    )

    assert response.status_code == 409
    assert response.json()["error"]["code"] == "task_not_in_daily_plan"


def test_complete_task_run_rejects_zero_trials() -> None:
    client = TestClient(create_app())
    headers = _auth(client, email="zero-trial@example.com")
    _, session_id = _today_session(client, headers)
    run_id = _task_run(client, headers, session_id)

    response = client.post(
        f"/api/v1/sessions/{session_id}/task-runs/{run_id}/complete",
        headers=headers,
    )

    assert response.status_code == 409
    assert response.json()["error"]["code"] == "task_run_has_no_trials"


def test_complete_session_rejects_empty_session() -> None:
    client = TestClient(create_app())
    headers = _auth(client, email="empty-session@example.com")
    _, session_id = _today_session(client, headers)

    response = client.post(f"/api/v1/sessions/{session_id}/complete", headers=headers)

    assert response.status_code == 409
    assert response.json()["error"]["code"] == "session_has_no_task_runs"


def test_complete_session_rejects_partially_completed_plan() -> None:
    client = TestClient(create_app())
    headers = _auth(client, email="partial-session@example.com")
    _, session_id = _today_session(client, headers, ["visual-n-back", "stroop"])
    run_id = _task_run(client, headers, session_id)
    assert _add_trials(client, headers, session_id, run_id, [
        {"trial_index": 1, "stimulus": {"p": 1}, "response": {"k": "match"},
         "correct": True, "reaction_ms": 700}
    ]) == 201
    _complete_task_run(client, headers, session_id, run_id)

    response = client.post(f"/api/v1/sessions/{session_id}/complete", headers=headers)

    assert response.status_code == 409
    assert response.json()["error"]["code"] == "session_plan_incomplete"


def test_complete_session_rejects_legacy_unplanned_run() -> None:
    client = TestClient(create_app())
    headers = _auth(client, email="legacy-off-plan@example.com")
    plan_id, session_id = _today_session(client, headers)
    plan = client.app.state.store.get_daily_plan_by_id(plan_id)
    session = client.app.state.store.get_session(session_id=session_id, user_id=plan.user_id)
    now = datetime.now(UTC)
    session.task_runs.append(
        TaskRunRecord(
            id="task_run_legacy_off_plan",
            task_slug="stroop",
            task_version="1.0.0",
            started_at=now,
            completed_at=now,
            trials=[
                TrialRecord(
                    trial_index=1,
                    stimulus={"word": "red"},
                    response={"key": "red"},
                    correct=True,
                    reaction_ms=700,
                )
            ],
        )
    )

    response = client.post(f"/api/v1/sessions/{session_id}/complete", headers=headers)

    assert response.status_code == 409
    assert response.json()["error"]["code"] == "session_has_unplanned_task_runs"


def test_cannot_add_trials_to_completed_session() -> None:
    client = TestClient(create_app())
    headers = _auth(client)
    _, session_id = _today_session(client, headers)
    run_id = _task_run(client, headers, session_id)
    assert _add_trials(client, headers, session_id, run_id, [
        {"trial_index": 1, "stimulus": {"p": 1}, "response": {"k": "match"}, "correct": True, "reaction_ms": 700}
    ]) == 201
    _complete_task_run(client, headers, session_id, run_id)
    complete = client.post(f"/api/v1/sessions/{session_id}/complete", headers=headers)
    assert complete.status_code == 200

    status = _add_trials(client, headers, session_id, run_id, [
        {"trial_index": 2, "stimulus": {"p": 2}, "response": {"k": "none"}, "correct": True, "reaction_ms": 700}
    ])
    assert status == 409


def test_complete_session_is_idempotent() -> None:
    client = TestClient(create_app())
    headers = _auth(client, email="idem@example.com")
    _, session_id = _today_session(client, headers)
    run_id = _task_run(client, headers, session_id)
    _add_trials(client, headers, session_id, run_id, [
        {"trial_index": 1, "stimulus": {"p": 1}, "response": {"k": "match"}, "correct": True, "reaction_ms": 700}
    ])
    _complete_task_run(client, headers, session_id, run_id)

    first = client.post(f"/api/v1/sessions/{session_id}/complete", headers=headers)
    second = client.post(f"/api/v1/sessions/{session_id}/complete", headers=headers)
    assert first.status_code == 200
    assert second.status_code == 200
    assert second.json()["data"]["status"] == "completed"


def test_trial_index_conflict_returns_409() -> None:
    client = TestClient(create_app())
    headers = _auth(client, email="conflict@example.com")
    _, session_id = _today_session(client, headers)
    run_id = _task_run(client, headers, session_id)
    assert _add_trials(client, headers, session_id, run_id, [
        {"trial_index": 1, "stimulus": {"p": 1}, "response": {"k": "match"}, "correct": True, "reaction_ms": 700}
    ]) == 201

    response = client.post(
        f"/api/v1/sessions/{session_id}/task-runs/{run_id}/trials:batch",
        headers=headers,
        json={"trials": [
            {"trial_index": 1, "stimulus": {"p": 2}, "response": {"k": "none"}, "correct": False, "reaction_ms": 800}
        ]},
    )
    assert response.status_code == 409
    assert response.json()["error"]["code"] == "trial_index_conflict"


def test_task_version_mismatch_returns_422() -> None:
    client = TestClient(create_app())
    headers = _auth(client, email="ver@example.com")
    _, session_id = _today_session(client, headers)
    response = client.post(
        f"/api/v1/sessions/{session_id}/task-runs",
        headers=headers,
        json={"task_slug": "visual-n-back", "task_version": "9.9.9"},
    )
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "task_version_mismatch"


def test_reaction_trial_requires_reaction_ms() -> None:
    client = TestClient(create_app())
    headers = _auth(client, email="rxn@example.com")
    _, session_id = _today_session(client, headers)
    run_id = _task_run(client, headers, session_id, slug="visual-n-back")
    response = client.post(
        f"/api/v1/sessions/{session_id}/task-runs/{run_id}/trials:batch",
        headers=headers,
        json={"trials": [
            {"trial_index": 1, "stimulus": {"p": 1}, "response": {"k": "match"}, "correct": True, "reaction_ms": None}
        ]},
    )
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "validation_error"


def test_progress_summary_populates_domain_trends() -> None:
    client = TestClient(create_app())
    headers = _auth(client, email="trend@example.com")
    _, session_id = _today_session(client, headers)
    run_id = _task_run(client, headers, session_id, slug="visual-n-back")
    _add_trials(client, headers, session_id, run_id, [
        {"trial_index": i, "stimulus": {"p": i}, "response": {"k": "match"}, "correct": True, "reaction_ms": 700}
        for i in range(1, 6)
    ])
    _complete_task_run(client, headers, session_id, run_id)
    client.post(f"/api/v1/sessions/{session_id}/complete", headers=headers)

    progress = client.get("/api/v1/progress/summary", headers=headers).json()["data"]
    domains = {row["domain"]: row for row in progress["domains"]}
    assert "working_memory" in domains
    assert domains["working_memory"]["trial_count"] == 5
    assert domains["working_memory"]["accuracy"] == 1.0
