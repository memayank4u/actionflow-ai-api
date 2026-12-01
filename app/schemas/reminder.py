from __future__ import annotations

from datetime import datetime, timezone
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, field_validator

from app.core.datetime_utils import ensure_utc

ReminderChannel = Literal["mobile_local", "web_notification", "in_app"]
ReminderStatus = Literal["scheduled", "triggered", "dismissed", "cancelled"]


class ReminderCreateRequest(BaseModel):
    task_id: UUID
    scheduled_at: datetime
    channel: ReminderChannel = "in_app"

    @field_validator("scheduled_at")
    @classmethod
    def normalize_scheduled_at(cls, v: datetime) -> datetime:
        if v.tzinfo is None:
            return v.replace(tzinfo=timezone.utc)
        return v.astimezone(timezone.utc)


class ReminderResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    task_id: UUID
    user_id: UUID
    scheduled_at: datetime
    channel: ReminderChannel
    status: ReminderStatus
    created_at: datetime
    updated_at: datetime

    @field_validator("scheduled_at", "created_at", "updated_at", mode="before")
    @classmethod
    def normalize_dt(cls, v: datetime) -> datetime:
        return ensure_utc(v)  # type: ignore[return-value]


class ReminderListResponse(BaseModel):
    items: list[ReminderResponse]
    total: int
