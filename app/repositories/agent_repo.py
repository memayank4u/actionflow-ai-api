from __future__ import annotations

from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.agent_execution import AgentExecution
from app.models.agent_session import AgentSession
from app.models.agent_suggestion import AgentSuggestion
from app.models.approval import Approval


class AgentRepository:
    """User-scoped persistence layer for agent sessions, suggestions, approvals, and executions."""

    def __init__(self, db: Session) -> None:
        self.db = db

    def get_session(self, user_id: UUID, session_id: UUID) -> AgentSession | None:
        return self.db.scalar(
            select(AgentSession).where(AgentSession.user_id == user_id, AgentSession.id == session_id)
        )

    def list_sessions(
        self,
        user_id: UUID,
        *,
        status: str | None = None,
        limit: int = 20,
        offset: int = 0,
    ) -> tuple[list[AgentSession], int]:
        conditions = [AgentSession.user_id == user_id]
        if status:
            conditions.append(AgentSession.status == status)
        total = self.db.scalar(select(func.count(AgentSession.id)).where(*conditions)) or 0
        items = list(
            self.db.scalars(
                select(AgentSession)
                .where(*conditions)
                .order_by(AgentSession.created_at.desc())
                .limit(limit)
                .offset(offset)
            )
        )
        return items, int(total)

    def list_suggestions_for_session(self, user_id: UUID, session_id: UUID) -> list[AgentSuggestion]:
        return list(
            self.db.scalars(
                select(AgentSuggestion)
                .where(AgentSuggestion.user_id == user_id, AgentSuggestion.session_id == session_id)
                .order_by(AgentSuggestion.created_at.asc())
            )
        )

    def get_suggestion(self, user_id: UUID, suggestion_id: UUID) -> AgentSuggestion | None:
        return self.db.scalar(
            select(AgentSuggestion).where(
                AgentSuggestion.user_id == user_id,
                AgentSuggestion.id == suggestion_id,
            )
        )

    def get_approval_by_suggestion(self, user_id: UUID, suggestion_id: UUID) -> Approval | None:
        return self.db.scalar(
            select(Approval).where(Approval.user_id == user_id, Approval.suggestion_id == suggestion_id)
        )

    def get_execution_by_idempotency(self, user_id: UUID, idempotency_key: str) -> AgentExecution | None:
        return self.db.scalar(
            select(AgentExecution).where(
                AgentExecution.user_id == user_id,
                AgentExecution.idempotency_key == idempotency_key,
            )
        )

    def list_executions_for_suggestion(self, user_id: UUID, suggestion_id: UUID) -> list[AgentExecution]:
        return list(
            self.db.scalars(
                select(AgentExecution)
                .where(AgentExecution.user_id == user_id, AgentExecution.suggestion_id == suggestion_id)
                .order_by(AgentExecution.executed_at.asc())
            )
        )
