from __future__ import annotations

from datetime import datetime
from uuid import UUID

from sqlalchemy import and_, select
from sqlalchemy.orm import Session

from app.models.reminder import Reminder


class ReminderRepository:
    """User-scoped data-access layer for reminders."""

    def __init__(self, db: Session) -> None:
        self.db = db

    def get_by_id(self, user_id: UUID, reminder_id: UUID) -> Reminder | None:
        return self.db.scalar(select(Reminder).where(Reminder.user_id == user_id, Reminder.id == reminder_id))

    def list_for_user(
        self,
        user_id: UUID,
        *,
        status: str | None = None,
        task_id: UUID | None = None,
    ) -> list[Reminder]:
        conditions = [Reminder.user_id == user_id]
        if status:
            conditions.append(Reminder.status == status)
        if task_id:
            conditions.append(Reminder.task_id == task_id)
        return list(
            self.db.scalars(select(Reminder).where(and_(*conditions)).order_by(Reminder.scheduled_at.asc()))
        )

    def create(
        self,
        *,
        user_id: UUID,
        task_id: UUID,
        scheduled_at: datetime,
        channel: str = "in_app",
    ) -> Reminder:
        reminder = Reminder(
            user_id=user_id,
            task_id=task_id,
            scheduled_at=scheduled_at,
            channel=channel,
            status="scheduled",
        )
        self.db.add(reminder)
        self.db.flush()
        return reminder

    def delete(self, reminder: Reminder) -> None:
        self.db.delete(reminder)
        self.db.flush()
