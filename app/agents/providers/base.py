from __future__ import annotations

from datetime import date
from typing import Protocol

from app.schemas.agent import AIExtractionEnvelope


class AIProvider(Protocol):
    """Provider-agnostic interface for structured task extraction."""

    name: str

    def extract_actions(
        self,
        *,
        input_text: str,
        user_timezone: str,
        reference_date: date,
    ) -> AIExtractionEnvelope:
        """Analyze everyday text and return unverified structured task suggestions."""
        ...
