from __future__ import annotations

from app.agents.providers.base import AIProvider
from app.agents.providers.external_providers import CloudAIProvider, LocalOllamaProvider
from app.agents.providers.mock_provider import MockAIProvider
from app.core.config import get_settings


def get_ai_provider(override: str | None = None) -> AIProvider:
    """Resolve the active AI provider without coupling callers to any single vendor."""
    provider_name = (override or get_settings().ai_provider).lower()
    if provider_name == "local":
        return LocalOllamaProvider()
    if provider_name == "cloud":
        return CloudAIProvider()
    return MockAIProvider()
