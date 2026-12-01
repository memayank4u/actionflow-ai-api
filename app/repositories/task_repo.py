from __future__ import annotations

from datetime import date
from uuid import UUID

from sqlalchemy import and_, func, or_, select
from sqlalchemy.orm import Session

from app.core.datetime_utils import utc_now
from app.models.task import Task


class TaskRepository:
    """User-scoped data-access layer for tasks."""

    def __init__(self, db: Session) -> None:
        self.db = db

    def _base_filter(self, user_id: UUID):
        return and_(Task.user_id == user_id, Task.deleted_at.is_(None))

    def get_by_id(self, user_id: UUID, task_id: UUID) -> Task | None:
        return self.db.scalar(select(Task).where(self._base_filter(user_id), Task.id == task_id))

    def list_for_user(
        self,
        user_id: UUID,
        *,
        status: str | None = None,
        priority: str | None = None,
        due_filter: str | None = None,
        today_local: date | None = None,
        search: str | None = None,
        limit: int = 20,
        offset: int = 0,
    ) -> tuple[list[Task], int]:
        conditions = [self._base_filter(user_id)]
        if status:
            conditions.append(Task.status == status)
        if priority:
            conditions.append(Task.priority == priority)
        if search:
            term = f"%{search.strip()}%"
            conditions.append(or_(Task.title.ilike(term), Task.description.ilike(term)))
        if due_filter and today_local:
            if due_filter == "today":
                conditions.append(Task.due_date == today_local)
            elif due_filter == "upcoming":
                conditions.append(
                    and_(Task.due_date.is_not(None), Task.due_date > today_local, Task.status != "completed")
                )
            elif due_filter == "overdue":
                conditions.append(
                    and_(Task.due_date.is_not(None), Task.due_date < today_local, Task.status != "completed")
                )

        where_clause = and_(*conditions)
        total = self.db.scalar(select(func.count(Task.id)).where(where_clause)) or 0
        items = list(
            self.db.scalars(
                select(Task)
                .where(where_clause)
                .order_by(Task.due_date.is_(None), Task.due_date.asc(), Task.created_at.desc())
                .limit(limit)
                .offset(offset)
            )
        )
        return items, int(total)

    def get_summary(self, user_id: UUID, today_local: date) -> dict[str, int]:
        base = self._base_filter(user_id)
        total = self.db.scalar(select(func.count(Task.id)).where(base)) or 0
        due_today = (
            self.db.scalar(
                select(func.count(Task.id)).where(
                    base, Task.due_date == today_local, Task.status != "completed"
                )
            )
            or 0
        )
        upcoming = (
            self.db.scalar(
                select(func.count(Task.id)).where(
                    base, Task.due_date.is_not(None), Task.due_date > today_local, Task.status != "completed"
                )
            )
            or 0
        )
        completed = self.db.scalar(select(func.count(Task.id)).where(base, Task.status == "completed")) or 0
        return {
            "total": int(total),
            "due_today": int(due_today),
            "upcoming": int(upcoming),
            "completed": int(completed),
        }

    def create(
        self,
        *,
        user_id: UUID,
        title: str,
        description: str | None = None,
        priority: str = "medium",
        due_date: date | None = None,
        source_session_id: UUID | None = None,
    ) -> Task:
        task = Task(
            user_id=user_id,
            title=title,
            description=description,
            priority=priority,
            due_date=due_date,
            source_session_id=source_session_id,
        )
        self.db.add(task)
        self.db.flush()
        return task

    def save(self, task: Task) -> Task:
        self.db.add(task)
        self.db.flush()
        return task

    def soft_delete(self, task: Task) -> None:
        task.deleted_at = utc_now()
        self.db.add(task)
        self.db.flush()
