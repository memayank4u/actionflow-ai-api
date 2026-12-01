from __future__ import annotations

from datetime import date, datetime
from typing import Any
from uuid import UUID

from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.core.exceptions import BadRequestError
from app.schemas.reminder import ReminderChannel, ReminderCreateRequest
from app.schemas.task import TaskCreateRequest, TaskPriority, TaskStatus, TaskUpdateRequest
from app.services.reminder_service import ReminderService
from app.services.task_service import TaskService


class CreateTaskToolInput(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    description: str | None = Field(default=None, max_length=5000)
    priority: TaskPriority = "medium"
    due_date: date | None = None


class CreateTaskTool:
    name = "create_task"
    requires_confirmation = False

    def execute(
        self,
        *,
        db: Session,
        user_id: UUID,
        payload: dict[str, Any],
        source_session_id: UUID | None = None,
        confirm_destructive: bool = False,
    ) -> dict[str, Any]:
        args = CreateTaskToolInput.model_validate(payload)
        task = TaskService(db).create_task(
            user_id,
            TaskCreateRequest(**args.model_dump()),
            source_session_id=source_session_id,
            commit=False,
        )
        return {"task_id": str(task.id), "title": task.title}


class UpdateTaskToolInput(BaseModel):
    target_task_id: UUID
    title: str | None = Field(default=None, min_length=1, max_length=200)
    description: str | None = None
    priority: TaskPriority | None = None
    status: TaskStatus | None = None
    due_date: date | None = None
    clear_due_date: bool = False


class UpdateTaskTool:
    name = "update_task"
    requires_confirmation = False

    def execute(
        self,
        *,
        db: Session,
        user_id: UUID,
        payload: dict[str, Any],
        source_session_id: UUID | None = None,
        confirm_destructive: bool = False,
    ) -> dict[str, Any]:
        args = UpdateTaskToolInput.model_validate(payload)
        task = TaskService(db).update_task(
            user_id,
            args.target_task_id,
            TaskUpdateRequest(
                title=args.title,
                description=args.description,
                priority=args.priority,
                status=args.status,
                due_date=args.due_date,
                clear_due_date=args.clear_due_date,
            ),
            commit=False,
        )
        return {"task_id": str(task.id), "status": task.status}


class TargetTaskToolInput(BaseModel):
    target_task_id: UUID


class CompleteTaskTool:
    name = "complete_task"
    requires_confirmation = False

    def execute(
        self,
        *,
        db: Session,
        user_id: UUID,
        payload: dict[str, Any],
        source_session_id: UUID | None = None,
        confirm_destructive: bool = False,
    ) -> dict[str, Any]:
        args = TargetTaskToolInput.model_validate(payload)
        task = TaskService(db).complete_task(user_id, args.target_task_id, commit=False)
        return {"task_id": str(task.id), "status": task.status}


class DeleteTaskTool:
    name = "delete_task"
    requires_confirmation = True

    def execute(
        self,
        *,
        db: Session,
        user_id: UUID,
        payload: dict[str, Any],
        source_session_id: UUID | None = None,
        confirm_destructive: bool = False,
    ) -> dict[str, Any]:
        if not confirm_destructive:
            raise BadRequestError(
                "Destructive task deletion requires explicit confirmation (confirm_destructive=true)",
                code="CONFIRMATION_REQUIRED",
            )
        args = TargetTaskToolInput.model_validate(payload)
        TaskService(db).delete_task(user_id, args.target_task_id, commit=False)
        return {"task_id": str(args.target_task_id), "deleted": True}


class ScheduleReminderToolInput(BaseModel):
    target_task_id: UUID | None = None
    title: str | None = Field(default=None, min_length=1, max_length=200)
    description: str | None = None
    priority: TaskPriority = "medium"
    due_date: date | None = None
    scheduled_at: datetime
    channel: ReminderChannel = "in_app"


class ScheduleReminderTool:
    name = "schedule_reminder"
    requires_confirmation = False

    def execute(
        self,
        *,
        db: Session,
        user_id: UUID,
        payload: dict[str, Any],
        source_session_id: UUID | None = None,
        confirm_destructive: bool = False,
    ) -> dict[str, Any]:
        args = ScheduleReminderToolInput.model_validate(payload)
        task_id = args.target_task_id
        if task_id is None:
            if not args.title:
                raise BadRequestError("Either target_task_id or title is required to schedule a reminder")
            created_task = TaskService(db).create_task(
                user_id,
                TaskCreateRequest(
                    title=args.title,
                    description=args.description,
                    priority=args.priority,
                    due_date=args.due_date or args.scheduled_at.date(),
                ),
                source_session_id=source_session_id,
                commit=False,
            )
            task_id = created_task.id

        reminder = ReminderService(db).create_reminder(
            user_id,
            ReminderCreateRequest(
                task_id=task_id,
                scheduled_at=args.scheduled_at,
                channel=args.channel,
            ),
            commit=False,
        )
        return {
            "reminder_id": str(reminder.id),
            "task_id": str(task_id),
            "scheduled_at": reminder.scheduled_at.isoformat(),
        }


class ListTasksToolInput(BaseModel):
    status: TaskStatus | None = None
    limit: int = Field(default=20, ge=1, le=50)


class ListTasksTool:
    name = "list_tasks"
    requires_confirmation = False

    def execute(
        self,
        *,
        db: Session,
        user_id: UUID,
        payload: dict[str, Any],
        source_session_id: UUID | None = None,
        confirm_destructive: bool = False,
    ) -> dict[str, Any]:
        args = ListTasksToolInput.model_validate(payload)
        items, total = TaskService(db).tasks.list_for_user(user_id, status=args.status, limit=args.limit)
        return {"count": total, "task_ids": [str(t.id) for t in items]}
