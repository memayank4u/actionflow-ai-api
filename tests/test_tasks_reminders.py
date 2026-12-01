from __future__ import annotations

from datetime import datetime, timedelta, timezone

from fastapi.testclient import TestClient

from tests.conftest import register_and_login


def test_task_crud_and_complete(client: TestClient) -> None:
    headers, _ = register_and_login(client, email="tasks@example.com")

    create_res = client.post(
        "/tasks",
        headers=headers,
        json={
            "title": "Prepare quarterly report",
            "description": "Include Q4 metrics",
            "priority": "high",
            "due_date": "2026-12-05",
        },
    )
    assert create_res.status_code == 201
    task = create_res.json()
    task_id = task["id"]
    assert task["status"] == "pending"

    list_res = client.get("/tasks?priority=high", headers=headers)
    assert list_res.status_code == 200
    assert list_res.json()["total"] == 1
    assert list_res.json()["summary"]["total"] == 1

    patch_res = client.patch(
        f"/tasks/{task_id}",
        headers=headers,
        json={"title": "Prepare Q4 report v2", "priority": "medium"},
    )
    assert patch_res.status_code == 200
    assert patch_res.json()["title"] == "Prepare Q4 report v2"

    complete_res = client.post(f"/tasks/{task_id}/complete", headers=headers)
    assert complete_res.status_code == 200
    assert complete_res.json()["status"] == "completed"
    assert complete_res.json()["completed_at"] is not None

    del_res = client.delete(f"/tasks/{task_id}", headers=headers)
    assert del_res.status_code == 204

    get_deleted = client.get(f"/tasks/{task_id}", headers=headers)
    assert get_deleted.status_code == 404


def test_reminder_crud(client: TestClient) -> None:
    headers, _ = register_and_login(client, email="rem@example.com")
    task = client.post(
        "/tasks",
        headers=headers,
        json={"title": "Call supplier", "priority": "medium"},
    ).json()

    future_dt = (datetime.now(timezone.utc) + timedelta(days=1)).isoformat()
    rem_res = client.post(
        "/reminders",
        headers=headers,
        json={"task_id": task["id"], "scheduled_at": future_dt, "channel": "mobile_local"},
    )
    assert rem_res.status_code == 201
    rem_id = rem_res.json()["id"]

    list_res = client.get("/reminders", headers=headers)
    assert list_res.status_code == 200
    assert list_res.json()["total"] == 1

    del_res = client.delete(f"/reminders/{rem_id}", headers=headers)
    assert del_res.status_code == 204
    assert client.get("/reminders", headers=headers).json()["total"] == 0
