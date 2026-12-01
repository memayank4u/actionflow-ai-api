from __future__ import annotations

from functools import lru_cache
from typing import Literal

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings loaded exclusively from environment variables or .env."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    app_name: str = "ActionFlow AI API"
    app_env: Literal["development", "test", "production"] = "development"
    app_version: str = "0.1.0"
    debug: bool = False

    database_url: str = "mysql+pymysql://root:@127.0.0.1:3306/actionflow_ai"

    jwt_secret_key: str = Field(
        default="dev-only-change-before-prod-secret-key-9876543210",
        min_length=32,
    )
    jwt_algorithm: str = "HS256"
    jwt_expire_minutes: int = 60

    cors_origins: str = "http://localhost:8080,http://localhost:3000,http://127.0.0.1:8080"

    ai_provider: Literal["mock", "local", "cloud"] = "mock"
    ollama_base_url: str = "http://127.0.0.1:11434"
    ollama_model: str = "llama3.2"
    cloud_ai_api_key: str = ""
    cloud_ai_model: str = ""

    agent_rate_limit_per_min: int = 20
    auth_rate_limit_per_min: int = 10
    max_input_chars: int = 10000

    @property
    def cors_origin_list(self) -> list[str]:
        """Parse comma-separated CORS origins into a clean list."""
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return cached settings instance."""
    return Settings()
