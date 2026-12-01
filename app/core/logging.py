from __future__ import annotations

import json
import logging
from datetime import datetime, timezone
from typing import Any

REDACTED_KEYS = {
    "password",
    "password_hash",
    "authorization",
    "token",
    "access_token",
    "input_text",
    "api_key",
    "secret",
}


class JsonFormatter(logging.Formatter):
    """Structured JSON formatter that strips sensitive keys before emission."""

    def format(self, record: logging.LogRecord) -> str:
        payload: dict[str, Any] = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
        }
        extra = getattr(record, "extra_data", None)
        if isinstance(extra, dict):
            for key, value in extra.items():
                if key.lower() in REDACTED_KEYS:
                    payload[key] = "[REDACTED]"
                else:
                    payload[key] = value
        if record.exc_info:
            payload["exception"] = self.formatException(record.exc_info)
        return json.dumps(payload, default=str)


def configure_logging(level: int = logging.INFO) -> logging.Logger:
    """Configure root application logger with privacy-safe JSON output."""
    logger = logging.getLogger("actionflow")
    if not logger.handlers:
        handler = logging.StreamHandler()
        handler.setFormatter(JsonFormatter())
        logger.addHandler(handler)
    logger.setLevel(level)
    logger.propagate = False
    return logger


logger = configure_logging()
