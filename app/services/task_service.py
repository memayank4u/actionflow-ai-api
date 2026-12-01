from __future__ import annotations

from uuid import UUID

from sqlalchemy.orm import Session

from app.core.datetime_utils import current_date_in_timezone, utc_now
from app.core.exceptions import NotFoundError
from app.models.task import Task
from app.models.user import User
from app.repositories.audit_repo import AuditRepository
from app.repositories.task_repo import TaskRepository
from app.schemas.task import (
    TaskCreateRequest,
    TaskListResponse,
    TaskResponse,
    TaskSummaryResponse,
    TaskUpdateRequest,
)


class TaskService:
    """Application service for user-isolated task management."""

    def __init__(self, db: Session) -> None:
        self.db = db
        self.tasks = TaskRepository(db)
        self.audit = AuditRepository(db)

    def list_tasks(
        self,
        user: User,
        *,
        status: str | None = None,
        priority: str | None = None,
        due_filter: str | None = None,
        search: str | None = None,
        limit: int = 20,
        offset: int = 0,
    ) -> TaskListResponse:
        today_local = current_date_in_timezone(user.timezone)
        items, total = self.tasks.list_for_user(
            user.id,
            status=status,
            priority=priority,
            due_filter=due_filter,
            today_local=today_local,
            search=search,
            limit=limit,
            offset=offset,
        )
        summary = self.tasks.get_summary(user.id, today_local)
        return TaskListResponse(
            items=[TaskResponse.model_validate(t) for t in items],
            total=total,
            limit=limit,
            offset=offset,
            summary=TaskSummaryResponse(**summary),
        )

    def create_task(
        self,
        user_id: UUID,
        payload: TaskCreateRequest,
        *,
        source_session_id: UUID | None = None,
        commit: bool = True,
    ) -> Task:
        task = self.tasks.create(
            user_id=user_id,
            title=payload.title,
            description=payload.description,
            priority=payload.priority,
            due_date=payload.due_date,
            source_session_id=source_session_id,
        )
        self.audit.create(
            user_id=user_id,
            event_type="task.created",
            entity_type="task",
            entity_id=task.id,
            metadata={"priority": task.priority, "has_due_date": task.due_date is not None},
        )
        if commit:
            self.db.commit()
            self.db.refresh(task)
        return task

    def get_task(self, user_id: UUID, task_id: UUID) -> Task:
        task = self.tasks.get_by_id(user_id, task_id)
        if not task:
            raise NotFoundError("Task not found")
        return task

    def update_task(
        self,
        user_id: UUID,
        task_id: UUID,
        payload: TaskUpdateRequest,
        *,
        commit: bool = True,
    ) -> Task:
        task = self.get_task(user_id, task_id)
        changed: list[str] = []
        if payload.title is not None:
            task.title = payload.title
            changed.append("title")
        if payload.description is not None:
            task.description = payload.description
            changed.append("description")
        if payload.priority is not None:
            task.priority = payload.priority
            changed.append("priority")
        if payload.status is not None:
            task.status = payload.status
            if payload.status == "completed" and task.completed_at is None:
                task.completed_at = utc_now()
            elif payload.status != "completed":
                task.completed_at = None
            changed.append("status")
        if payload.clear_due_date:
            task.due_date = None
            changed.append("due_date")
        elif payload.due_date is not None:
            task.due_date = payload.due_date
            changed.append("due_date")

        self.tasks.save(task)
        self.audit.create(
            user_id=user_id,
            event_type="task.updated",
            entity_type="task",
            entity_id=task.id,
            metadata={"fields": changed},
        )
        if commit:
            self.db.commit()
            self.db.refresh(task)
        return task

    def complete_task(self, user_id: UUID, task_id: UUID, *, commit: bool = True) -> Task:
        task = self.get_task(user_id, task_id)
        if task.status != "completed":
            task.status = "completed"
            task.completed_at = utc_now()
            self.tasks.save(task)
            self.audit.create(
                user_id=user_id,
                event_type="task.completed",
                entity_type="task",
                entity_id=task.id,
            )
            if commit:
                self.db.commit()
                self.db.refresh(task)
        return task

    def delete_task(self, user_id: UUID, task_id: UUID, *, commit: bool = True) -> None:
        task = self.get_task(user_id, task_id)
        self.tasks.soft_delete(task)
        self.audit.create(
            user_id=user_id,
            event_type="task.deleted",
            entity_type="task",
            entity_id=task.id,
        )
        if commit:
            self.db.commit()
