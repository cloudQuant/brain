from fastapi.testclient import TestClient

from app.main import create_app


def _auth(client: TestClient, email: str = "resume@example.com") -> dict[str, str]:
    response = client.post(
        "/api/v1/auth/register",
        json={
            "email": email,
            "password": "StrongPass1",
            "display_name": "Resumer",
            "birth_year": 1990,
        },
    )
    assert response.status_code == 201
    return {"Authorization": f"Bearer {response.json()['data']['access_token']}"}


def _today_plan(client: TestClient, headers: dict[str, str]) -> dict[str, object]:
    return client.get("/api/v1/daily-plans/today", headers=headers).json()["data"]


def _start_session(client: TestClient, headers: dict[str, str]) -> tuple[str, str]:
    plan = client.put(
        "/api/v1/daily-plans/today",
        headers=headers,
        json={"selected_task_slugs": ["visual-n-back"]},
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


def _submit_trials(
    client: TestClient, headers: dict[str, str], session_id: str, run_id: str, count: int
) -> int:
    trials = [
        {
            "trial_index": i,
            "stimulus": {"p": i},
            "response": {"k": "match"},
            "correct": True,
            "reaction_ms": 700,
        }
        for i in range(1, count + 1)
    ]
    response = client.post(
        f"/api/v1/sessions/{session_id}/task-runs/{run_id}/trials:batch",
        headers=headers,
        json={"trials": trials},
    )
    return response.status_code


# --- interrupt / resume lifecycle (FR-6) ---


def test_interrupt_via_patch_marks_interrupted() -> None:
    client = TestClient(create_app())
    headers = _auth(client, email="interrupt@example.com")
    _, session_id = _start_session(client, headers)

    response = client.patch(
        f"/api/v1/sessions/{session_id}", headers=headers, json={"status": "interrupted"}
    )
    assert response.status_code == 200
    assert response.json()["data"]["status"] == "interrupted"


def test_interrupt_is_idempotent() -> None:
    client = TestClient(create_app())
    headers = _auth(client, email="idem-interrupt@example.com")
    _, session_id = _start_session(client, headers)

    first = client.patch(
        f"/api/v1/sessions/{session_id}", headers=headers, json={"status": "interrupted"}
    )
    second = client.patch(
        f"/api/v1/sessions/{session_id}", headers=headers, json={"status": "interrupted"}
    )
    assert first.status_code == 200
    assert second.status_code == 200
    assert second.json()["data"]["status"] == "interrupted"


def test_patch_rejects_unknown_status() -> None:
    client = TestClient(create_app())
    headers = _auth(client, email="badstatus@example.com")
    _, session_id = _start_session(client, headers)

    response = client.patch(
        f"/api/v1/sessions/{session_id}", headers=headers, json={"status": "frozen"}
    )
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "validation_error"


def test_post_sessions_resumes_interrupted_session() -> None:
    client = TestClient(create_app())
    headers = _auth(client, email="resume1@example.com")
    plan_id, session_id = _start_session(client, headers)

    client.patch(
        f"/api/v1/sessions/{session_id}", headers=headers, json={"status": "interrupted"}
    )

    resumed = client.post(
        "/api/v1/sessions", headers=headers, json={"daily_plan_id": plan_id}
    ).json()["data"]
    assert resumed["id"] == session_id  # same session, not a duplicate
    assert resumed["status"] == "active"  # interrupted -> active on resume


def test_post_sessions_returns_active_session_without_duplicate() -> None:
    client = TestClient(create_app())
    headers = _auth(client, email="nodup@example.com")
    plan_id, session_id = _start_session(client, headers)

    second = client.post(
        "/api/v1/sessions", headers=headers, json={"daily_plan_id": plan_id}
    ).json()["data"]
    assert second["id"] == session_id  # no duplicate session created


def test_completed_plan_blocks_new_session() -> None:
    client = TestClient(create_app())
    headers = _auth(client, email="completed@example.com")
    plan_id, session_id = _start_session(client, headers)
    run_id = _task_run(client, headers, session_id)
    _submit_trials(client, headers, session_id, run_id, count=2)
    client.post(
        f"/api/v1/sessions/{session_id}/task-runs/{run_id}/complete", headers=headers
    )
    client.post(f"/api/v1/sessions/{session_id}/complete", headers=headers)

    response = client.post(
        "/api/v1/sessions", headers=headers, json={"daily_plan_id": plan_id}
    )
    assert response.status_code == 409
    assert response.json()["error"]["code"] == "session_already_completed"


def test_patch_completed_session_returns_409() -> None:
    client = TestClient(create_app())
    headers = _auth(client, email="patchdone@example.com")
    _, session_id = _start_session(client, headers)
    run_id = _task_run(client, headers, session_id)
    _submit_trials(client, headers, session_id, run_id, count=1)
    client.post(
        f"/api/v1/sessions/{session_id}/task-runs/{run_id}/complete", headers=headers
    )
    client.post(f"/api/v1/sessions/{session_id}/complete", headers=headers)

    response = client.patch(
        f"/api/v1/sessions/{session_id}", headers=headers, json={"status": "interrupted"}
    )
    assert response.status_code == 409
    assert response.json()["error"]["code"] == "session_not_active"


# --- task-level resume: completed tasks are skipped, never re-scored ---


def test_complete_task_run_marks_done_and_survives_resume() -> None:
    client = TestClient(create_app())
    headers = _auth(client, email="taskdone@example.com")
    plan_id, session_id = _start_session(client, headers)
    run_id = _task_run(client, headers, session_id)
    _submit_trials(client, headers, session_id, run_id, count=1)

    completed = client.post(
        f"/api/v1/sessions/{session_id}/task-runs/{run_id}/complete", headers=headers
    ).json()["data"]
    assert completed["completed_at"] is not None

    client.patch(
        f"/api/v1/sessions/{session_id}", headers=headers, json={"status": "interrupted"}
    )
    resumed = client.post(
        "/api/v1/sessions", headers=headers, json={"daily_plan_id": plan_id}
    ).json()["data"]
    # The finished task run still carries completed_at after resume -> the
    # frontend skips it and lands on the next unfinished task.
    runs = {run["task_slug"]: run for run in resumed["task_runs"]}
    assert runs["visual-n-back"]["completed_at"] is not None


def test_complete_task_run_is_idempotent() -> None:
    client = TestClient(create_app())
    headers = _auth(client, email="idem-run@example.com")
    _, session_id = _start_session(client, headers)
    run_id = _task_run(client, headers, session_id)
    _submit_trials(client, headers, session_id, run_id, count=1)

    first = client.post(
        f"/api/v1/sessions/{session_id}/task-runs/{run_id}/complete", headers=headers
    )
    second = client.post(
        f"/api/v1/sessions/{session_id}/task-runs/{run_id}/complete", headers=headers
    )
    assert first.status_code == 200
    assert second.status_code == 200
    assert first.json()["data"]["completed_at"] == second.json()["data"]["completed_at"]


def test_complete_task_run_missing_returns_404() -> None:
    client = TestClient(create_app())
    headers = _auth(client, email="missing@example.com")
    _, session_id = _start_session(client, headers)

    response = client.post(
        f"/api/v1/sessions/{session_id}/task-runs/task_run_bogus/complete", headers=headers
    )
    assert response.status_code == 404
    assert response.json()["error"]["code"] == "task_run_not_found"


def test_complete_task_run_on_completed_session_returns_409() -> None:
    client = TestClient(create_app())
    headers = _auth(client, email="runconflict@example.com")
    _, session_id = _start_session(client, headers)
    run_id = _task_run(client, headers, session_id)
    _submit_trials(client, headers, session_id, run_id, count=1)
    client.post(
        f"/api/v1/sessions/{session_id}/task-runs/{run_id}/complete", headers=headers
    )
    client.post(f"/api/v1/sessions/{session_id}/complete", headers=headers)

    response = client.post(
        f"/api/v1/sessions/{session_id}/task-runs/{run_id}/complete", headers=headers
    )
    assert response.status_code == 409
    assert response.json()["error"]["code"] == "session_not_active"


def test_second_run_for_same_task_returns_409() -> None:
    client = TestClient(create_app())
    headers = _auth(client, email="conflict2@example.com")
    _, session_id = _start_session(client, headers)
    first = client.post(
        f"/api/v1/sessions/{session_id}/task-runs",
        headers=headers,
        json={"task_slug": "visual-n-back", "task_version": "1.0.0"},
    )
    second = client.post(
        f"/api/v1/sessions/{session_id}/task-runs",
        headers=headers,
        json={"task_slug": "visual-n-back", "task_version": "1.0.0"},
    )
    assert first.status_code == 201
    assert second.status_code == 409
    assert second.json()["error"]["code"] == "task_run_conflict"


# --- trial-level resume: an interrupted in-progress run keeps its trials ---


def test_trial_level_resume_reuses_run_and_appends_trials() -> None:
    client = TestClient(create_app())
    headers = _auth(client, email="trial@example.com")
    plan_id, session_id = _start_session(client, headers)
    run_id = _task_run(client, headers, session_id)

    # Trials 1-2 submitted, then the user pauses mid-task.
    assert _submit_trials(client, headers, session_id, run_id, count=2) == 201
    client.patch(
        f"/api/v1/sessions/{session_id}", headers=headers, json={"status": "interrupted"}
    )

    # Resume: same session reactivated.
    resumed = client.post(
        "/api/v1/sessions", headers=headers, json={"daily_plan_id": plan_id}
    ).json()["data"]
    assert resumed["status"] == "active"

    # Submit trials 3-4 to the SAME run -> no conflict, run now holds 4.
    trials = [
        {
            "trial_index": i,
            "stimulus": {"p": i},
            "response": {"k": "match"},
            "correct": True,
            "reaction_ms": 710,
        }
        for i in range(3, 5)
    ]
    append = client.post(
        f"/api/v1/sessions/{session_id}/task-runs/{run_id}/trials:batch",
        headers=headers,
        json={"trials": trials},
    )
    assert append.status_code == 201
    assert append.json()["data"]["accepted"] == 2

    final = client.post(
        "/api/v1/sessions", headers=headers, json={"daily_plan_id": plan_id}
    ).json()["data"]
    run = next(r for r in final["task_runs"] if r["id"] == run_id)
    assert run["trial_count"] == 4


def test_resubmitting_trial_index_after_resume_conflicts() -> None:
    client = TestClient(create_app())
    headers = _auth(client, email="reconflict@example.com")
    plan_id, session_id = _start_session(client, headers)
    run_id = _task_run(client, headers, session_id)
    _submit_trials(client, headers, session_id, run_id, count=2)
    client.patch(
        f"/api/v1/sessions/{session_id}", headers=headers, json={"status": "interrupted"}
    )
    client.post("/api/v1/sessions", headers=headers, json={"daily_plan_id": plan_id})

    # Re-submitting trial_index 1 to the same run is still a conflict (FR-6
    # integrity: no re-scoring).
    response = client.post(
        f"/api/v1/sessions/{session_id}/task-runs/{run_id}/trials:batch",
        headers=headers,
        json={"trials": [
            {"trial_index": 1, "stimulus": {"p": 1}, "response": {"k": "match"},
             "correct": False, "reaction_ms": 800}
        ]},
    )
    assert response.status_code == 409
    assert response.json()["error"]["code"] == "trial_index_conflict"


# --- progress / resumable lookup ---


def test_interrupted_session_excluded_from_progress() -> None:
    client = TestClient(create_app())
    headers = _auth(client, email="progress@example.com")
    _, session_id = _start_session(client, headers)
    run_id = _task_run(client, headers, session_id)
    _submit_trials(client, headers, session_id, run_id, count=3)
    client.patch(
        f"/api/v1/sessions/{session_id}", headers=headers, json={"status": "interrupted"}
    )

    progress = client.get("/api/v1/progress/summary", headers=headers).json()["data"]
    assert progress["completed_sessions"] == 0  # interrupted, not completed


def test_resumable_endpoint_returns_404_when_none() -> None:
    client = TestClient(create_app())
    headers = _auth(client, email="noresume@example.com")
    plan = _today_plan(client, headers)

    response = client.get(
        "/api/v1/sessions/resumable", headers=headers, params={"daily_plan_id": plan["id"]}
    )
    assert response.status_code == 404
    assert response.json()["error"]["code"] == "no_resumable_session"


def test_resumable_endpoint_returns_active_or_interrupted() -> None:
    client = TestClient(create_app())
    headers = _auth(client, email="hasresume@example.com")
    plan_id, session_id = _start_session(client, headers)

    active = client.get(
        "/api/v1/sessions/resumable", headers=headers, params={"daily_plan_id": plan_id}
    )
    assert active.status_code == 200
    assert active.json()["data"]["id"] == session_id
    assert active.json()["data"]["status"] == "active"

    client.patch(
        f"/api/v1/sessions/{session_id}", headers=headers, json={"status": "interrupted"}
    )
    interrupted = client.get(
        "/api/v1/sessions/resumable", headers=headers, params={"daily_plan_id": plan_id}
    )
    assert interrupted.status_code == 200
    assert interrupted.json()["data"]["status"] == "interrupted"


def test_resumable_endpoint_returns_404_for_completed_plan() -> None:
    client = TestClient(create_app())
    headers = _auth(client, email="doneplan@example.com")
    plan_id, session_id = _start_session(client, headers)
    run_id = _task_run(client, headers, session_id)
    _submit_trials(client, headers, session_id, run_id, count=1)
    client.post(
        f"/api/v1/sessions/{session_id}/task-runs/{run_id}/complete", headers=headers
    )
    client.post(f"/api/v1/sessions/{session_id}/complete", headers=headers)

    response = client.get(
        "/api/v1/sessions/resumable", headers=headers, params={"daily_plan_id": plan_id}
    )
    assert response.status_code == 404
    assert response.json()["error"]["code"] == "no_resumable_session"


def test_resume_then_complete_counts_once() -> None:
    client = TestClient(create_app())
    headers = _auth(client, email="countonce@example.com")
    plan_id, session_id = _start_session(client, headers)
    run_id = _task_run(client, headers, session_id)
    _submit_trials(client, headers, session_id, run_id, count=2)
    client.patch(
        f"/api/v1/sessions/{session_id}", headers=headers, json={"status": "interrupted"}
    )
    # Resume and finish the same session.
    client.post("/api/v1/sessions", headers=headers, json={"daily_plan_id": plan_id})
    client.post(
        f"/api/v1/sessions/{session_id}/task-runs/{run_id}/complete", headers=headers
    )
    client.post(f"/api/v1/sessions/{session_id}/complete", headers=headers)

    progress = client.get("/api/v1/progress/summary", headers=headers).json()["data"]
    assert progress["completed_sessions"] == 1  # counted once, not twice
