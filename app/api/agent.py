from __future__ import annotations

from uuid import UUID

from fastapi import APIRouter, Depends, Header, Query, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.config import get_settings
from app.core.rate_limit import rate_limiter
from app.db.session import get_db
from app.models.user import User
from app.schemas.agent import (
    AgentProcessRequest,
    AgentSessionListResponse,
    AgentSessionResponse,
    AgentSessionStatus,
    ApprovalResultResponse,
    ApproveSuggestionRequest,
    RejectSuggestionRequest,
)
from app.services.agent_service import AgentService

router = APIRouter(prefix="/agent", tags=["agent"])


@router.post("/process", response_model=AgentSessionResponse, status_code=status.HTTP_201_CREATED)
def process_input(
    payload: AgentProcessRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> AgentSessionResponse:
    settings = get_settings()
    rate_limiter.check(f"agent:{current_user.id}", max_requests=settings.agent_rate_limit_per_min)
    return AgentService(db).process_input(current_user, payload)


@router.get("/sessions", response_model=AgentSessionListResponse)
def list_sessions(
    status_filter: AgentSessionStatus | None = Query(default=None, alias="status"),
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> AgentSessionListResponse:
    return AgentService(db).list_sessions(
        current_user,
        status=status_filter,
        limit=limit,
        offset=offset,
    )


@router.get("/sessions/{session_id}", response_model=AgentSessionResponse)
def get_session(
    session_id: UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> AgentSessionResponse:
    return AgentService(db).get_session(current_user, session_id)


@router.post("/suggestions/{suggestion_id}/approve", response_model=ApprovalResultResponse)
def approve_suggestion(
    suggestion_id: UUID,
    payload: ApproveSuggestionRequest | None = None,
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ApprovalResultResponse:
    return AgentService(db).approve_suggestion(
        current_user,
        suggestion_id,
        payload or ApproveSuggestionRequest(),
        idempotency_key=idempotency_key,
    )


@router.post("/suggestions/{suggestion_id}/reject")
def reject_suggestion(
    suggestion_id: UUID,
    payload: RejectSuggestionRequest | None = None,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, str]:
    return AgentService(db).reject_suggestion(
        current_user,
        suggestion_id,
        payload or RejectSuggestionRequest(),
    )
