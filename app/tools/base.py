from __future__ import annotations

from typing import Any, Protocol
from uuid import UUID

from sqlalchemy.orm import Session


class BaseTool(Protocol):
    """Contract for controlled tools executable only after explicit user approval."""

    name: str
    requires_confirmation: bool

    def execute(
        self,
        *,
        db: Session,
        user_id: UUID,
        payload: dict[str, Any],
        source_session_id: UUID | None = None,
        confirm_destructive: bool = False,
    ) -> dict[str, Any]: ...
