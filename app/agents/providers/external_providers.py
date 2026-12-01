from __future__ import annotations

import json
from datetime import date

import httpx

from app.core.config import get_settings
from app.core.exceptions import ExternalProviderError
from app.schemas.agent import AIExtractionEnvelope


class LocalOllamaProvider:
    """Optional local Ollama provider using structured JSON output."""

    name = "local"

    def extract_actions(
        self,
        *,
        input_text: str,
        user_timezone: str,
        reference_date: date,
    ) -> AIExtractionEnvelope:
        settings = get_settings()
        prompt = (
            f"Today is {reference_date.isoformat()} in timezone {user_timezone}. "
            "Extract actionable tasks as JSON with keys summary and tasks[]. "
            "Never invent dates; set due_date=null if missing or ambiguous.\n\n"
            f"Input:\n{input_text}"
        )
        try:
            res = httpx.post(
                f"{settings.ollama_base_url.rstrip('/')}/api/chat",
                json={
                    "model": settings.ollama_model,
                    "stream": False,
                    "format": "json",
                    "messages": [{"role": "user", "content": prompt}],
                },
                timeout=30.0,
            )
            res.raise_for_status()
            content = res.json()["message"]["content"]
            return AIExtractionEnvelope.model_validate(json.loads(content))
        except Exception as exc:
            raise ExternalProviderError("Local Ollama provider failed or returned invalid JSON") from exc


class CloudAIProvider:
    """Config-gated cloud provider stub; refuses calls unless explicitly configured."""

    name = "cloud"

    def extract_actions(
        self,
        *,
        input_text: str,
        user_timezone: str,
        reference_date: date,
    ) -> AIExtractionEnvelope:
        settings = get_settings()
        if not settings.cloud_ai_api_key or not settings.cloud_ai_model:
            raise ExternalProviderError(
                "Cloud AI provider is not configured. Set CLOUD_AI_API_KEY and CLOUD_AI_MODEL or use AI_PROVIDER=mock."
            )
        raise ExternalProviderError("Cloud AI provider adapter requires explicit provider activation.")
