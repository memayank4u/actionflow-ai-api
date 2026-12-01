"""Create a synthetic demo user, tasks, and pending AI suggestions for local/demo walkthroughs."""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.core.security import hash_password
from app.db.session import SessionLocal
from app.repositories.user_repo import UserRepository
from app.schemas.agent import AgentProcessRequest
from app.schemas.task import TaskCreateRequest
from app.services.agent_service import AgentService
from app.services.task_service import TaskService


def main() -> None:
    db = SessionLocal()
    try:
        repo = UserRepository(db)
        email = "demo@example.com"
        user = repo.get_by_email(email)
        if not user:
            user = repo.create(
                name="Demo User",
                email=email,
                password_hash=hash_password("DemoPass123!"),
                timezone="Asia/Kolkata",
                preferred_ai_provider="mock",
            )
            db.commit()
            db.refresh(user)

        task_service = TaskService(db)
        existing_tasks, _ = task_service.tasks.list_for_user(user.id)
        if not existing_tasks:
            task_service.create_task(
                user.id,
                TaskCreateRequest(
                    title="Review Q4 product metrics",
                    description="Check activation funnel before Friday sync",
                    priority="high",
                ),
            )
            task_service.create_task(
                user.id,
                TaskCreateRequest(
                    title="Prepare LinkedIn demo clip",
                    description="60-second end-to-end Smart Inbox walkthrough",
                    priority="medium",
                ),
            )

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
        print(f"Synthetic demo seeded for {email} (password: DemoPass123!)")
    finally:
        db.close()


if __name__ == "__main__":
    main()
