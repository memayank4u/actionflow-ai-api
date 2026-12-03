"""Create or reset a synthetic demo user, tasks, and pending AI suggestions."""

from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

from sqlalchemy import delete

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.core.security import hash_password
from app.db.session import SessionLocal
from app.models.agent_execution import AgentExecution
from app.models.agent_session import AgentSession
from app.models.agent_suggestion import AgentSuggestion
from app.models.approval import Approval
from app.models.audit_log import AuditLog
from app.models.reminder import Reminder
from app.models.task import Task
from app.repositories.user_repo import UserRepository
from app.schemas.agent import AgentProcessRequest
from app.schemas.task import TaskCreateRequest
from app.services.agent_service import AgentService
from app.services.task_service import TaskService


def reset_user_demo_data(db, user_id) -> None:
    """Delete all tasks, sessions, suggestions, approvals, reminders, and logs for user."""
    for model in (
        AgentExecution,
        Approval,
        Reminder,
        AuditLog,
        AgentSuggestion,
        Task,
        AgentSession,
    ):
        db.execute(delete(model).where(model.user_id == user_id))
    db.commit()


def main() -> None:
    parser = argparse.ArgumentParser(description="Seed synthetic ActionFlow AI demo data.")
    parser.add_argument(
        "--reset",
        action="store_true",
        help="Wipe existing demo data for the target demo user before seeding.",
    )
    args = parser.parse_args()

    email = os.getenv("DEMO_USER_EMAIL", "demo@example.com")
    password = os.getenv("DEMO_USER_PASSWORD", "FlowDemo#2026!")

    db = SessionLocal()
    try:
        repo = UserRepository(db)
        user = repo.get_by_email(email)
        if not user:
            user = repo.create(
                name="Demo User",
                email=email,
                password_hash=hash_password(password),
                timezone="Asia/Kolkata",
                preferred_ai_provider="mock",
            )
            db.commit()
            db.refresh(user)
        elif args.reset:
            user.password_hash = hash_password(password)
            user.preferred_ai_provider = "mock"
            db.commit()
            reset_user_demo_data(db, user.id)

        task_service = TaskService(db)
        existing_tasks, _ = task_service.tasks.list_for_user(user.id)
        if not existing_tasks:
            baseline = task_service.create_task(
                user.id,
                TaskCreateRequest(
                    title="Review Q4 product metrics",
                    description="Check activation funnel before Friday sync",
                    priority="high",
                ),
            )
            task_service.complete_task(user.id, baseline.id)

        agent_service = AgentService(db)
        sessions, _ = agent_service.repo.list_sessions(user.id)
        if not sessions:
            agent_service.process_input(
                user,
                AgentProcessRequest(
                    input_text=(
                        "Please finish the homepage by Friday, send the updated quotation "
                        "to the client and arrange a meeting for Monday."
                    )
                ),
            )
        print(f"Synthetic demo seeded for {email} (password read from DEMO_USER_PASSWORD).")
    finally:
        db.close()


if __name__ == "__main__":
    main()
