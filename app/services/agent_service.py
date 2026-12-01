from __future__ import annotations

import hashlib
from typing import Any
from uuid import UUID

from pydantic import ValidationError
from sqlalchemy.orm import Session

from app.agents.providers.base import AIProvider
from app.agents.providers.factory import get_ai_provider
from app.agents.validator import validate_extraction
from app.core.datetime_utils import current_date_in_timezone
from app.core.exceptions import (
    AppError,
    ConflictError,
    ExternalProviderError,
    NotFoundError,
)
from app.models.agent_execution import AgentExecution
from app.models.agent_session import AgentSession
from app.models.agent_suggestion import AgentSuggestion
from app.models.approval import Approval
from app.models.user import User
from app.repositories.agent_repo import AgentRepository
from app.repositories.audit_repo import AuditRepository
from app.schemas.agent import (
    AgentExecutionResponse,
    AgentProcessRequest,
    AgentSessionListItem,
    AgentSessionListResponse,
    AgentSessionResponse,
    AgentSuggestionResponse,
    ApprovalResultResponse,
    ApproveSuggestionRequest,
    ExtractedTaskItem,
    RejectSuggestionRequest,
)
from app.tools.registry import tool_registry


class AgentService:
    """Orchestrates controlled agent processing, user approvals, and idempotent tool execution."""

    def __init__(self, db: Session, provider: AIProvider | None = None) -> None:
        self.db = db
        self.repo = AgentRepository(db)
        self.audit = AuditRepository(db)
        self.provider = provider

    def process_input(self, user: User, payload: AgentProcessRequest) -> AgentSessionResponse:
        effective_tz = payload.timezone or user.timezone
        reference_date = current_date_in_timezone(effective_tz)
        provider = self.provider or get_ai_provider()
        input_hash = hashlib.sha256(
            f"{reference_date.isoformat()}|{payload.input_text}".encode("utf-8")
        ).hexdigest()

        session = AgentSession(
            user_id=user.id,
            input_text=payload.input_text,
            input_hash=input_hash,
            user_timezone=effective_tz,
            reference_date=reference_date,
            provider_used=provider.name,
            status="received",
        )
        self.db.add(session)
        self.db.flush()

        session.status = "processing"
        self.db.flush()

        try:
            raw_envelope = provider.extract_actions(
                input_text=payload.input_text,
                user_timezone=effective_tz,
                reference_date=reference_date,
            )
            envelope = validate_extraction(raw_envelope)
        except ExternalProviderError as exc:
            session.status = "failed"
            session.error_message = exc.message
            self.audit.create(
                user_id=user.id,
                event_type="agent.session_failed",
                entity_type="agent_session",
                entity_id=session.id,
                metadata={"provider": provider.name, "reason": exc.code},
            )
            self.db.commit()
            raise
        except (ValidationError, ValueError) as exc:
            session.status = "failed"
            session.error_message = "AI output failed schema validation"
            self.audit.create(
                user_id=user.id,
                event_type="agent.validation_failed",
                entity_type="agent_session",
                entity_id=session.id,
                metadata={"provider": provider.name},
            )
            self.db.commit()
            raise ExternalProviderError("AI provider returned invalid structured output") from exc

        session.summary = envelope.summary
        session.status = "suggestions_ready"
        self.db.flush()

        suggestions: list[AgentSuggestion] = []
        for item in envelope.tasks:
            suggestion_payload = self._build_suggestion_payload(item)
            suggestion = AgentSuggestion(
                session_id=session.id,
                user_id=user.id,
                action_type=item.suggested_tool,
                payload=suggestion_payload,
                confidence=item.confidence,
                due_date_confidence=item.due_date_confidence,
                source_text=item.source_text,
                requires_clarification=item.requires_clarification,
                clarification_question=item.clarification_question,
                status="pending",
            )
            self.db.add(suggestion)
            suggestions.append(suggestion)

        session.status = "awaiting_approval" if suggestions else "completed"
        self.audit.create(
            user_id=user.id,
            event_type="agent.session_processed",
            entity_type="agent_session",
            entity_id=session.id,
            metadata={"suggestion_count": len(suggestions), "status": session.status},
        )
        self.db.commit()
        return self._serialize_session(user.id, session, suggestions)

    def _build_suggestion_payload(self, item: ExtractedTaskItem) -> dict[str, Any]:
        data: dict[str, Any] = {
            "title": item.title,
            "description": item.description,
            "priority": item.priority,
            "due_date": item.due_date.isoformat() if item.due_date else None,
        }
        if item.target_task_id is not None:
            data["target_task_id"] = str(item.target_task_id)
        if item.reminder_time is not None:
            data["scheduled_at"] = item.reminder_time.isoformat()
        return data

    def list_sessions(
        self,
        user: User,
        *,
        status: str | None = None,
        limit: int = 20,
        offset: int = 0,
    ) -> AgentSessionListResponse:
        sessions, total = self.repo.list_sessions(user.id, status=status, limit=limit, offset=offset)
        items: list[AgentSessionListItem] = []
        for sess in sessions:
            suggestions = self.repo.list_suggestions_for_session(user.id, sess.id)
            items.append(
                AgentSessionListItem(
                    id=sess.id,
                    status=sess.status,  # type: ignore[arg-type]
                    summary=sess.summary,
                    provider_used=sess.provider_used,
                    reference_date=sess.reference_date,
                    user_timezone=sess.user_timezone,
                    suggestion_count=len(suggestions),
                    created_at=sess.created_at,
                )
            )
        return AgentSessionListResponse(items=items, total=total, limit=limit, offset=offset)

    def get_session(self, user: User, session_id: UUID) -> AgentSessionResponse:
        session = self.repo.get_session(user.id, session_id)
        if not session:
            raise NotFoundError("Agent session not found")
        suggestions = self.repo.list_suggestions_for_session(user.id, session.id)
        return self._serialize_session(user.id, session, suggestions)

    def approve_suggestion(
        self,
        user: User,
        suggestion_id: UUID,
        payload: ApproveSuggestionRequest,
        *,
        idempotency_key: str | None = None,
    ) -> ApprovalResultResponse:
        suggestion = self.repo.get_suggestion(user.id, suggestion_id)
        if not suggestion:
            raise NotFoundError("Suggestion not found")

        effective_key = (idempotency_key or f"approve:{suggestion_id}")[:128]

        # Idempotent replay check
        existing_exec = self.repo.get_execution_by_idempotency(user.id, effective_key)
        existing_approval = self.repo.get_approval_by_suggestion(user.id, suggestion.id)
        if existing_exec and existing_approval:
            return ApprovalResultResponse(
                suggestion_id=suggestion.id,
                session_id=suggestion.session_id,
                decision=existing_approval.decision,
                status=suggestion.status,
                execution=AgentExecutionResponse.model_validate(existing_exec),
            )
        if existing_approval:
            if existing_approval.decision == "rejected":
                raise ConflictError("Suggestion was already rejected", code="ALREADY_REJECTED")
            prev_execs = self.repo.list_executions_for_suggestion(user.id, suggestion.id)
            if prev_execs:
                return ApprovalResultResponse(
                    suggestion_id=suggestion.id,
                    session_id=suggestion.session_id,
                    decision=existing_approval.decision,
                    status=suggestion.status,
                    execution=AgentExecutionResponse.model_validate(prev_execs[-1]),
                )

        if suggestion.status == "rejected":
            raise ConflictError("Suggestion was already rejected", code="ALREADY_REJECTED")

        merged_payload = dict(suggestion.payload)
        decision = "approved"
        if payload.edited_payload is not None:
            edits = payload.edited_payload.model_dump(exclude_none=True, mode="json")
            clear_due = edits.pop("clear_due_date", False)
            merged_payload.update(edits)
            if clear_due:
                merged_payload["due_date"] = None
            suggestion.edited_payload = merged_payload
            decision = "edited_approved"

        session = self.repo.get_session(user.id, suggestion.session_id)
        if session:
            session.status = "executing"

        tool = tool_registry.get(suggestion.action_type)
        try:
            tool_result = tool.execute(
                db=self.db,
                user_id=user.id,
                payload=merged_payload,
                source_session_id=suggestion.session_id,
                confirm_destructive=payload.confirm_destructive,
            )
        except AppError:
            self.db.rollback()
            raise
        except Exception as exc:
            self.db.rollback()
            execution = AgentExecution(
                suggestion_id=suggestion.id,
                user_id=user.id,
                tool_name=suggestion.action_type,
                idempotency_key=effective_key,
                status="failed",
                error_message=str(exc)[:500],
            )
            suggestion_row = self.repo.get_suggestion(user.id, suggestion_id)
            if suggestion_row:
                suggestion_row.status = "failed"
            self.db.add(execution)
            self.audit.create(
                user_id=user.id,
                event_type="agent.execution_failed",
                entity_type="agent_suggestion",
                entity_id=suggestion_id,
                metadata={"tool_name": suggestion.action_type},
            )
            self.db.commit()
            raise

        approval = Approval(
            suggestion_id=suggestion.id,
            user_id=user.id,
            decision=decision,
            idempotency_key=effective_key,
        )
        execution = AgentExecution(
            suggestion_id=suggestion.id,
            user_id=user.id,
            tool_name=suggestion.action_type,
            idempotency_key=effective_key,
            status="succeeded",
            result=tool_result,
        )
        suggestion.status = "executed"
        self.db.add(approval)
        self.db.add(execution)
        self.db.flush()

        self._sync_session_completion(user.id, suggestion.session_id)
        self.audit.create(
            user_id=user.id,
            event_type="agent.suggestion_approved",
            entity_type="agent_suggestion",
            entity_id=suggestion.id,
            metadata={"tool_name": suggestion.action_type, "decision": decision},
        )
        self.db.commit()
        self.db.refresh(execution)

        return ApprovalResultResponse(
            suggestion_id=suggestion.id,
            session_id=suggestion.session_id,
            decision=decision,
            status=suggestion.status,
            execution=AgentExecutionResponse.model_validate(execution),
        )

    def reject_suggestion(
        self,
        user: User,
        suggestion_id: UUID,
        payload: RejectSuggestionRequest,
    ) -> dict[str, str]:
        suggestion = self.repo.get_suggestion(user.id, suggestion_id)
        if not suggestion:
            raise NotFoundError("Suggestion not found")

        existing_approval = self.repo.get_approval_by_suggestion(user.id, suggestion.id)
        if existing_approval:
            if existing_approval.decision == "rejected":
                return {
                    "suggestion_id": str(suggestion.id),
                    "status": "rejected",
                    "decision": "rejected",
                }
            raise ConflictError("Suggestion was already approved", code="ALREADY_APPROVED")

        approval = Approval(
            suggestion_id=suggestion.id,
            user_id=user.id,
            decision="rejected",
            reason=payload.reason,
            idempotency_key=f"reject:{suggestion.id}",
        )
        suggestion.status = "rejected"
        self.db.add(approval)
        self.db.flush()

        self._sync_session_completion(user.id, suggestion.session_id)
        self.audit.create(
            user_id=user.id,
            event_type="agent.suggestion_rejected",
            entity_type="agent_suggestion",
            entity_id=suggestion.id,
        )
        self.db.commit()
        return {
            "suggestion_id": str(suggestion.id),
            "status": "rejected",
            "decision": "rejected",
        }

    def _sync_session_completion(self, user_id: UUID, session_id: UUID) -> None:
        session = self.repo.get_session(user_id, session_id)
        if not session:
            return
        suggestions = self.repo.list_suggestions_for_session(user_id, session_id)
        if any(s.status == "pending" for s in suggestions):
            session.status = "awaiting_approval"
        elif suggestions and all(s.status == "rejected" for s in suggestions):
            session.status = "rejected"
        elif any(s.status == "failed" for s in suggestions):
            session.status = "failed"
        else:
            session.status = "completed"
        self.db.add(session)

    def _serialize_session(
        self,
        user_id: UUID,
        session: AgentSession,
        suggestions: list[AgentSuggestion],
    ) -> AgentSessionResponse:
        suggestion_responses: list[AgentSuggestionResponse] = []
        for s in suggestions:
            execs = self.repo.list_executions_for_suggestion(user_id, s.id)
            suggestion_responses.append(
                AgentSuggestionResponse(
                    id=s.id,
                    session_id=s.session_id,
                    action_type=s.action_type,  # type: ignore[arg-type]
                    status=s.status,  # type: ignore[arg-type]
                    confidence=s.confidence,
                    due_date_confidence=s.due_date_confidence,
                    source_text=s.source_text,
                    requires_clarification=s.requires_clarification,
                    clarification_question=s.clarification_question,
                    payload=s.payload,
                    edited_payload=s.edited_payload,
                    created_at=s.created_at,
                    executions=[AgentExecutionResponse.model_validate(e) for e in execs],
                )
            )
        return AgentSessionResponse(
            id=session.id,
            status=session.status,  # type: ignore[arg-type]
            summary=session.summary,
            provider_used=session.provider_used,
            reference_date=session.reference_date,
            user_timezone=session.user_timezone,
            input_text=session.input_text,
            error_message=session.error_message,
            created_at=session.created_at,
            suggestions=suggestion_responses,
        )
