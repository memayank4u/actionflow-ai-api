from __future__ import annotations

from datetime import datetime, timedelta, timezone

from fastapi.testclient import TestClient

from tests.conftest import register_and_login


def test_cross_user_data_isolation(client: TestClient) -> None:
    headers_a, _ = register_and_login(client, email="alice@example.com")
    headers_b, _ = register_and_login(client, email="bob@example.com")

    task_a = client.post(
        "/tasks",
        headers=headers_a,
        json={"title": "Alice secret task", "priority": "high"},
    ).json()
    rem_a = client.post(
        "/reminders",
        headers=headers_a,
        json={
            "task_id": task_a["id"],
            "scheduled_at": (datetime.now(timezone.utc) + timedelta(hours=4)).isoformat(),
            "channel": "in_app",
        },
    ).json()

    # Bob cannot read, modify, complete, or delete Alice's task or reminder
    assert client.get(f"/tasks/{task_a['id']}", headers=headers_b).status_code == 404
    assert (
        client.patch(f"/tasks/{task_a['id']}", headers=headers_b, json={"title": "Hacked"}).status_code == 404
    )
    assert client.post(f"/tasks/{task_a['id']}/complete", headers=headers_b).status_code == 404
    assert client.delete(f"/tasks/{task_a['id']}", headers=headers_b).status_code == 404
    assert client.delete(f"/reminders/{rem_a['id']}", headers=headers_b).status_code == 404

    assert client.get("/tasks", headers=headers_b).json()["total"] == 0
    assert client.get("/reminders", headers=headers_b).json()["total"] == 0
