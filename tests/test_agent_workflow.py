from __future__ import annotations

from datetime import date
from typing import Any

from fastapi.testclient import TestClient

from app.agents.providers.mock_provider import MockAIProvider
from app.core.exceptions import ExternalProviderError
from app.services.agent_service import AgentService
from tests.conftest import TestingSessionLocal, register_and_login


class BrokenAIProvider:
    name = "broken_stub"

    def extract_actions(self, *, input_text: str, user_timezone: str, reference_date: date) -> Any:
        return {"invalid_key": "not an AIExtractionEnvelope"}


def test_agent_process_edit_approve_and_idempotency(client: TestClient) -> None:
    headers, _ = register_and_login(client, email="agent1@example.com", timezone="Asia/Kolkata")

    proc_res = client.post(
        "/agent/process",
        headers=headers,
        json={
            "input_text": "Please finish the homepage by Friday, send the updated quotation to the client and arrange a meeting for Monday."
        },
    )
    assert proc_res.status_code == 201
    session = proc_res.json()
    assert session["status"] == "awaiting_approval"
    assert len(session["suggestions"]) == 3

    first = session["suggestions"][0]
    second = session["suggestions"][1]
    third = session["suggestions"][2]

    # Edit & approve first suggestion
    approve_1 = client.post(
        f"/agent/suggestions/{first['id']}/approve",
        headers={**headers, "Idempotency-Key": f"idem-{first['id']}"},
        json={
            "edited_payload": {
                "title": "Finish ActionFlow homepage",
                "priority": "high",
            }
        },
    )
    assert approve_1.status_code == 200
    body_1 = approve_1.json()
    assert body_1["decision"] == "edited_approved"
    assert body_1["execution"]["status"] == "succeeded"
    created_task_id = body_1["execution"]["result"]["task_id"]

    # Duplicate approval retry MUST be idempotent (zero duplicate tasks)
    retry_1 = client.post(
        f"/agent/suggestions/{first['id']}/approve",
        headers={**headers, "Idempotency-Key": f"idem-{first['id']}"},
    )
    assert retry_1.status_code == 200
    assert retry_1.json()["execution"]["id"] == body_1["execution"]["id"]
    assert retry_1.json()["execution"]["result"]["task_id"] == created_task_id

    # Reject second suggestion
    reject_2 = client.post(
        f"/agent/suggestions/{second['id']}/reject",
        headers=headers,
        json={"reason": "Already sent"},
    )
    assert reject_2.status_code == 200
    assert reject_2.json()["status"] == "rejected"

    # Approving an already-rejected suggestion returns 409
    assert client.post(f"/agent/suggestions/{second['id']}/approve", headers=headers).status_code == 409

    # Approve third suggestion cleanly -> session transitions to completed
    approve_3 = client.post(f"/agent/suggestions/{third['id']}/approve", headers=headers)
    assert approve_3.status_code == 200

    sess_detail = client.get(f"/agent/sessions/{session['id']}", headers=headers).json()
    assert sess_detail["status"] == "completed"

    tasks_list = client.get("/tasks", headers=headers).json()
    assert tasks_list["total"] == 2
    assert any(t["title"] == "Finish ActionFlow homepage" for t in tasks_list["items"])


def test_destructive_delete_requires_confirmation(client: TestClient) -> None:
    headers, _ = register_and_login(client, email="del@example.com")
    task = client.post("/tasks", headers=headers, json={"title": "Temp task"}).json()

    proc = client.post(
        "/agent/process",
        headers=headers,
        json={"input_text": "Delete old temporary task"},
    ).json()
    sug_id = proc["suggestions"][0]["id"]

    # Without confirm_destructive=true -> blocked with 400 CONFIRMATION_REQUIRED
    blocked = client.post(
        f"/agent/suggestions/{sug_id}/approve",
        headers=headers,
        json={"edited_payload": {"target_task_id": task["id"]}},
    )
    assert blocked.status_code == 400
    assert blocked.json()["error"]["code"] == "CONFIRMATION_REQUIRED"
    assert client.get(f"/tasks/{task['id']}", headers=headers).status_code == 200

    # With confirm_destructive=true -> executes safely
    confirmed = client.post(
        f"/agent/suggestions/{sug_id}/approve",
        headers=headers,
        json={
            "edited_payload": {"target_task_id": task["id"]},
            "confirm_destructive": True,
        },
    )
    assert confirmed.status_code == 200
    assert confirmed.json()["execution"]["result"]["deleted"] is True
    assert client.get(f"/tasks/{task['id']}", headers=headers).status_code == 404


def test_agent_user_isolation_and_rate_limit(client: TestClient) -> None:
    headers_a, _ = register_and_login(client, email="owner@example.com")
    headers_b, _ = register_and_login(client, email="other@example.com")

    sess = client.post(
        "/agent/process",
        headers=headers_a,
        json={"input_text": "Prepare demo slides tomorrow"},
    ).json()
    sug_id = sess["suggestions"][0]["id"]

    assert client.get(f"/agent/sessions/{sess['id']}", headers=headers_b).status_code == 404
    assert client.post(f"/agent/suggestions/{sug_id}/approve", headers=headers_b).status_code == 404
    assert client.post(f"/agent/suggestions/{sug_id}/reject", headers=headers_b).status_code == 404
    assert client.get("/agent/sessions", headers=headers_b).json()["total"] == 0


def test_invalid_ai_output_fails_safely(client: TestClient) -> None:
    headers, user = register_and_login(client, email="broken@example.com")
    from uuid import UUID

    from app.models.user import User
    from app.schemas.agent import AgentProcessRequest

    db = TestingSessionLocal()
    try:
        db_user = db.get(User, UUID(user["id"]))
        assert db_user is not None
        service = AgentService(db, provider=BrokenAIProvider())  # type: ignore[arg-type]
        try:
            service.process_input(db_user, AgentProcessRequest(input_text="Finish report tomorrow"))
            assert False, "Expected ExternalProviderError"
        except ExternalProviderError:
            pass
    finally:
        db.close()

    sessions = client.get("/agent/sessions", headers=headers).json()
    assert sessions["total"] == 1
    assert sessions["items"][0]["status"] == "failed"


def test_oversized_and_whitespace_input_rejected(client: TestClient) -> None:
    headers, _ = register_and_login(client, email="bounds@example.com")
    assert client.post("/agent/process", headers=headers, json={"input_text": "   \n  "}).status_code == 422
    assert client.post("/agent/process", headers=headers, json={"input_text": "x" * 10001}).status_code == 422


def test_agent_rate_limit_enforced(client: TestClient) -> None:
    headers, _ = register_and_login(client, email="ratelimit@example.com")
    for _ in range(20):
        res = client.post("/agent/process", headers=headers, json={"input_text": "Hello"})
        assert res.status_code == 201
    limited = client.post("/agent/process", headers=headers, json={"input_text": "Hello again"})
    assert limited.status_code == 429
    assert limited.json()["error"]["code"] == "RATE_LIMIT_EXCEEDED"


def test_mock_provider_timezone_date_resolution() -> None:
    provider = MockAIProvider()
    # Tuesday 2026-12-01 -> Friday is 2026-12-04, Monday is 2026-12-07
    out = provider.extract_actions(
        input_text="Finish homepage by Friday and arrange meeting for Monday",
        user_timezone="Asia/Kolkata",
        reference_date=date(2026, 12, 1),
    )
    assert len(out.tasks) == 2
    assert str(out.tasks[0].due_date) == "2026-12-04"
    assert str(out.tasks[1].due_date) == "2026-12-07"
