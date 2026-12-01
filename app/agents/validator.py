from __future__ import annotations

from typing import Any

from app.schemas.agent import AIExtractionEnvelope, ExtractedTaskItem

MIN_DUE_DATE_CONFIDENCE = 0.70


def validate_extraction(raw_envelope: AIExtractionEnvelope | dict[str, Any]) -> AIExtractionEnvelope:
    """Apply deterministic business & safety validation to untrusted AI output."""
    envelope = (
        raw_envelope
        if isinstance(raw_envelope, AIExtractionEnvelope)
        else AIExtractionEnvelope.model_validate(raw_envelope)
    )
    validated_tasks: list[ExtractedTaskItem] = []
    for item in envelope.tasks:
        title = item.title.strip()
        if not title:
            continue

        due_date = item.due_date
        requires_clarification = item.requires_clarification
        clarification_question = item.clarification_question

        if due_date is not None and item.due_date_confidence < MIN_DUE_DATE_CONFIDENCE:
            due_date = None
            requires_clarification = True
            clarification_question = (
                clarification_question or "The deadline confidence is low. Please confirm the exact due date."
            )

        validated_tasks.append(
            item.model_copy(
                update={
                    "title": title[:200],
                    "description": item.description.strip() if item.description else None,
                    "due_date": due_date,
                    "requires_clarification": requires_clarification,
                    "clarification_question": clarification_question,
                }
            )
        )

    return AIExtractionEnvelope(summary=envelope.summary.strip(), tasks=validated_tasks)
