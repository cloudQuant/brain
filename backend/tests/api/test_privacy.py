from fastapi.testclient import TestClient

from app.main import create_app


def _register(client: TestClient, email: str) -> dict[str, object]:
    response = client.post(
        "/api/v1/auth/register",
        json={"email": email, "password": "StrongPass1", "display_name": email.split("@")[0]},
    )
    assert response.status_code == 201
    return response.json()["data"]


def _headers(user_data: dict[str, object]) -> dict[str, str]:
    return {"Authorization": f"Bearer {user_data['access_token']}"}


def _complete_a_session(client: TestClient, headers: dict[str, str]) -> None:
    plan = client.put(
        "/api/v1/daily-plans/today",
        headers=headers,
        json={"selected_task_slugs": ["visual-n-back"]},
    ).json()["data"]
    session = client.post(
        "/api/v1/sessions", headers=headers, json={"daily_plan_id": plan["id"]}
    ).json()["data"]
    run = client.post(
        f"/api/v1/sessions/{session['id']}/task-runs",
        headers=headers,
        json={"task_slug": "visual-n-back", "task_version": "1.0.0"},
    ).json()["data"]
    client.post(
        f"/api/v1/sessions/{session['id']}/task-runs/{run['id']}/trials:batch",
        headers=headers,
        json={
            "trials": [
                {
                    "trial_index": 1,
                    "stimulus": {"p": 1},
                    "response": {"k": "match"},
                    "correct": True,
                    "reaction_ms": 700,
                }
            ]
        },
    )
    client.post(
        f"/api/v1/sessions/{session['id']}/task-runs/{run['id']}/complete",
        headers=headers,
    )
    client.post(f"/api/v1/sessions/{session['id']}/complete", headers=headers)


def test_export_returns_user_data_with_disclaimer() -> None:
    client = TestClient(create_app())
    user = _register(client, "export@example.com")
    headers = _headers(user)
    _complete_a_session(client, headers)

    response = client.post("/api/v1/data/export", headers=headers)
    assert response.status_code == 200
    export = response.json()["data"]
    assert export["completed_sessions"] == 1
    assert len(export["sessions"]) == 1
    assert export["sessions"][0]["task_runs"][0]["task_slug"] == "visual-n-back"
    assert "disclaimer" in export


def test_delete_account_requires_confirmation() -> None:
    client = TestClient(create_app())
    user = _register(client, "del@example.com")
    response = client.request("DELETE", "/api/v1/me", headers=_headers(user), json={"confirm": "no"})
    assert response.status_code == 422


def test_delete_account_removes_user_and_invalidates_token() -> None:
    client = TestClient(create_app())
    user = _register(client, "del2@example.com")
    headers = _headers(user)

    response = client.request("DELETE", "/api/v1/me", headers=headers, json={"confirm": "DELETE"})
    assert response.status_code == 204

    # The token no longer resolves to a user (FR-22).
    me = client.get("/api/v1/me", headers=headers)
    assert me.status_code == 401


def test_family_summary_requires_consent() -> None:
    client = TestClient(create_app())
    owner = _register(client, "owner@example.com")
    viewer = _register(client, "viewer@example.com")
    response = client.get(
        f"/api/v1/family/summary/{owner['user']['id']}", headers=_headers(viewer)
    )
    assert response.status_code == 403
    assert response.json()["error"]["code"] == "forbidden"


def test_family_summary_after_consent_hides_raw_trials() -> None:
    client = TestClient(create_app())
    owner = _register(client, "owner2@example.com")
    viewer = _register(client, "viewer2@example.com")
    owner_headers = _headers(owner)
    viewer_headers = _headers(viewer)
    _complete_a_session(client, owner_headers)

    grant = client.post(
        "/api/v1/consent-grants",
        headers=owner_headers,
        json={"viewer_email": "viewer2@example.com"},
    )
    assert grant.status_code == 201

    response = client.get(
        f"/api/v1/family/summary/{owner['user']['id']}", headers=viewer_headers
    )
    assert response.status_code == 200
    summary = response.json()["data"]
    assert summary["completed_sessions"] == 1
    # NFR-11: no raw trials or session detail exposed to the family viewer.
    assert "sessions" not in summary
    assert "trials" not in summary


def test_consent_can_be_revoked() -> None:
    client = TestClient(create_app())
    owner = _register(client, "owner3@example.com")
    viewer = _register(client, "viewer3@example.com")
    owner_headers = _headers(owner)
    viewer_headers = _headers(viewer)

    client.post(
        "/api/v1/consent-grants",
        headers=owner_headers,
        json={"viewer_email": "viewer3@example.com"},
    )
    revoke = client.delete(
        f"/api/v1/consent-grants/{viewer['user']['id']}", headers=owner_headers
    )
    assert revoke.status_code == 204

    response = client.get(
        f"/api/v1/family/summary/{owner['user']['id']}", headers=viewer_headers
    )
    assert response.status_code == 403


def test_list_outgoing_and_incoming_grants() -> None:
    client = TestClient(create_app())
    owner = _register(client, "listowner@example.com")
    viewer = _register(client, "listviewer@example.com")
    owner_headers = _headers(owner)
    viewer_headers = _headers(viewer)

    grant = client.post(
        "/api/v1/consent-grants",
        headers=owner_headers,
        json={"viewer_email": "listviewer@example.com"},
    )
    assert grant.status_code == 201

    outgoing = client.get("/api/v1/consent-grants", headers=owner_headers).json()["data"]
    assert len(outgoing) == 1
    assert outgoing[0]["viewer_email"] == "listviewer@example.com"

    incoming = client.get("/api/v1/consent-grants/incoming", headers=viewer_headers).json()["data"]
    assert len(incoming) == 1
    assert incoming[0]["user_email"] == "listowner@example.com"
