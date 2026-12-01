from __future__ import annotations

from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.user import User


class UserRepository:
    """Data-access layer for user accounts."""

    def __init__(self, db: Session) -> None:
        self.db = db

    def get_by_id(self, user_id: UUID) -> User | None:
        return self.db.scalar(select(User).where(User.id == user_id))

    def get_by_email(self, email: str) -> User | None:
        return self.db.scalar(select(User).where(User.email == email.strip().lower()))

    def create(
        self, *, name: str, email: str, password_hash: str, timezone: str, preferred_ai_provider: str = "mock"
    ) -> User:
        user = User(
            name=name,
            email=email.strip().lower(),
            password_hash=password_hash,
            timezone=timezone,
            preferred_ai_provider=preferred_ai_provider,
        )
        self.db.add(user)
        self.db.flush()
        return user

    def update(self, user: User, *, name: str | None = None, timezone: str | None = None) -> User:
        if name is not None:
            user.name = name
        if timezone is not None:
            user.timezone = timezone
        self.db.add(user)
        self.db.flush()
        return user
