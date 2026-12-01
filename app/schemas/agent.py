from __future__ import annotations

from datetime import date, datetime
from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.core.datetime_utils import ensure_utc, validate_iana_timezone
from app.schemas.task import TaskPriority

AgentToolName = Literal[
    "create_task",
    "update_task",
    "complete_task",
    "delete_task",
    "schedule_reminder",
    "list_tasks",
]

AgentSessionStatus = Literal[
    "received",
    "processing",
    "suggestions_ready",
    "awaiting_approval",
    "approved",
    "rejected",
    "executing",
    "completed",
    "failed",
]

SuggestionStatus = Literal["pending", "edited", "approved", "rejected", "executed", "failed"]


class ExtractedTaskItem(BaseModel):
    """Schema returned by AI providers and validated before action planning."""

    title: str = Field(min_length=1, max_length=200)
    description: str | None = Field(default=None, max_length=5000)
    priority: TaskPriority = "medium"
    due_date: date | None = None
    due_date_confidence: float = Field(default=1.0, ge=0.0, le=1.0)
    source_text: str = Field(min_length=1, max_length=2000)
    requires_clarification: bool = False
    clarification_question: str | None = None
    suggested_tool: AgentToolName = "create_task"
    confidence: float = Field(default=0.9, ge=0.0, le=1.0)
    target_task_id: UUID | None = None
    reminder_time: datetime | None = None


class AIExtractionEnvelope(BaseModel):
    summary: str = Field(min_length=1, max_length=500)
    tasks: list[ExtractedTaskItem] = Field(default_factory=list)


class AgentProcessRequest(BaseModel):
    input_text: str = Field(min_length=1, max_length=10000)
    timezone: str | None = Field(default=None, max_length=64)

    @field_validator("input_text")
    @classmethod
    def clean_input(cls, v: str) -> str:
        cleaned = v.strip()
        if not cleaned:
            raise ValueError("input_text cannot be empty or whitespace")
        return cleaned

    @field_validator("timezone")
    @classmethod
    def check_tz(cls, v: str | None) -> str | None:
        if v is None:
            return None
        return validate_iana_timezone(v.strip())


class SuggestionPayloadEdit(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=200)
    description: str | None = Field(default=None, max_length=5000)
    priority: TaskPriority | None = None
    due_date: date | None = None
    clear_due_date: bool = False
    target_task_id: UUID | None = None
    scheduled_at: datetime | None = None


class ApproveSuggestionRequest(BaseModel):
    edited_payload: SuggestionPayloadEdit | None = None
    confirm_destructive: bool = False


class RejectSuggestionRequest(BaseModel):
    reason: str | None = Field(default=None, max_length=500)


class AgentExecutionResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    suggestion_id: UUID
    tool_name: str
    status: str
    result: dict[str, Any] | None
    error_message: str | None
    executed_at: datetime

    @field_validator("executed_at", mode="before")
    @classmethod
    def normalize_dt(cls, v: datetime) -> datetime:
        return ensure_utc(v)  # type: ignore[return-value]


class AgentSuggestionResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    session_id: UUID
    action_type: AgentToolName
    status: SuggestionStatus
    confidence: float
    due_date_confidence: float
    source_text: str
    requires_clarification: bool
    clarification_question: str | None
    payload: dict[str, Any]
    edited_payload: dict[str, Any] | None
    created_at: datetime
    executions: list[AgentExecutionResponse] = Field(default_factory=list)

    @field_validator("created_at", mode="before")
    @classmethod
    def normalize_dt(cls, v: datetime) -> datetime:
        return ensure_utc(v)  # type: ignore[return-value]


class AgentSessionResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    status: AgentSessionStatus
    summary: str | None
    provider_used: str
    reference_date: date
    user_timezone: str
    input_text: str
    error_message: str | None
    created_at: datetime
    suggestions: list[AgentSuggestionResponse] = Field(default_factory=list)

    @field_validator("created_at", mode="before")
    @classmethod
    def normalize_dt(cls, v: datetime) -> datetime:
        return ensure_utc(v)  # type: ignore[return-value]


class AgentSessionListItem(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    status: AgentSessionStatus
    summary: str | None
    provider_used: str
    reference_date: date
    user_timezone: str
    suggestion_count: int = 0
    created_at: datetime

    @field_validator("created_at", mode="before")
    @classmethod
    def normalize_dt(cls, v: datetime) -> datetime:
        return ensure_utc(v)  # type: ignore[return-value]


class AgentSessionListResponse(BaseModel):
    items: list[AgentSessionListItem]
    total: int
    limit: int
    offset: int


class ApprovalResultResponse(BaseModel):
    suggestion_id: UUID
    session_id: UUID
    decision: str
    status: str
    execution: AgentExecutionResponse
