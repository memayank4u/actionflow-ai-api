from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.db.session import check_database_connection, get_db

router = APIRouter(tags=["health"])


@router.get("/health")
def health_check(db: Session = Depends(get_db)) -> dict[str, str]:
    """Verify service health, database connectivity, and active AI provider."""
    settings = get_settings()
    check_database_connection(db)
    return {
        "status": "ok",
        "database": "connected",
        "ai_provider": settings.ai_provider,
        "version": settings.app_version,
    }
