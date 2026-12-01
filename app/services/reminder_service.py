from __future__ import annotations

from uuid import UUID

from sqlalchemy.orm import Session

from app.core.exceptions import NotFoundError
from app.models.reminder import Reminder
from app.repositories.audit_repo import AuditRepository
from app.repositories.reminder_repo import ReminderRepository
from app.repositories.task_repo import TaskRepository
from app.schemas.reminder import ReminderCreateRequest, ReminderListResponse, ReminderResponse


class ReminderService:
    """Application service for task reminders."""

    def __init__(self, db: Session) -> None:
        self.db = db
        self.reminders = ReminderRepository(db)
        self.tasks = TaskRepository(db)
        self.audit = AuditRepository(db)

    def list_reminders(
        self,
        user_id: UUID,
        *,
        status: str | None = None,
        task_id: UUID | None = None,
    ) -> ReminderListResponse:
        items = self.reminders.list_for_user(user_id, status=status, task_id=task_id)
        return ReminderListResponse(
            items=[ReminderResponse.model_validate(item) for item in items],
            total=len(items),
        )

    def create_reminder(
        self, user_id: UUID, payload: ReminderCreateRequest, *, commit: bool = True
    ) -> Reminder:
        task = self.tasks.get_by_id(user_id, payload.task_id)
        if not task:
            raise NotFoundError("Task not found")
        reminder = self.reminders.create(
            user_id=user_id,
            task_id=task.id,
            scheduled_at=payload.scheduled_at,
            channel=payload.channel,
        )
        self.audit.create(
            user_id=user_id,
            event_type="reminder.scheduled",
            entity_type="reminder",
            entity_id=reminder.id,
            metadata={"task_id": str(task.id), "channel": payload.channel},
        )
        if commit:
            self.db.commit()
            self.db.refresh(reminder)
        return reminder

    def delete_reminder(self, user_id: UUID, reminder_id: UUID) -> None:
        reminder = self.reminders.get_by_id(user_id, reminder_id)
        if not reminder:
            raise NotFoundError("Reminder not found")
        self.reminders.delete(reminder)
        self.audit.create(
            user_id=user_id,
            event_type="reminder.deleted",
            entity_type="reminder",
            entity_id=reminder_id,
        )
        self.db.commit()
