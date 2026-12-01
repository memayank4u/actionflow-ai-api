from __future__ import annotations

from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.exceptions import ConflictError, UnauthorizedError
from app.core.security import create_access_token, hash_password, verify_password
from app.models.user import User
from app.repositories.audit_repo import AuditRepository
from app.repositories.user_repo import UserRepository
from app.schemas.auth import (
    AuthTokenResponse,
    LoginRequest,
    RegisterRequest,
    UpdateProfileRequest,
    UserResponse,
)


class AuthService:
    """Handles registration, login, and user profile updates."""

    def __init__(self, db: Session) -> None:
        self.db = db
        self.users = UserRepository(db)
        self.audit = AuditRepository(db)

    def register(self, payload: RegisterRequest) -> AuthTokenResponse:
        if self.users.get_by_email(payload.email):
            raise ConflictError("An account with this email already exists", code="EMAIL_EXISTS")

        settings = get_settings()
        user = self.users.create(
            name=payload.name,
            email=payload.email,
            password_hash=hash_password(payload.password),
            timezone=payload.timezone,
            preferred_ai_provider=settings.ai_provider,
        )
        self.audit.create(
            user_id=user.id,
            event_type="auth.register",
            entity_type="user",
            entity_id=user.id,
            metadata={"timezone": user.timezone},
        )
        self.db.commit()
        self.db.refresh(user)
        return AuthTokenResponse(
            access_token=create_access_token(user.id),
            user=UserResponse.model_validate(user),
        )

    def login(self, payload: LoginRequest) -> AuthTokenResponse:
        user = self.users.get_by_email(payload.email)
        if not user or not verify_password(payload.password, user.password_hash):
            raise UnauthorizedError("Invalid email or password", code="INVALID_CREDENTIALS")

        self.audit.create(
            user_id=user.id,
            event_type="auth.login",
            entity_type="user",
            entity_id=user.id,
        )
        self.db.commit()
        return AuthTokenResponse(
            access_token=create_access_token(user.id),
            user=UserResponse.model_validate(user),
        )

    def update_profile(self, user: User, payload: UpdateProfileRequest) -> UserResponse:
        updated = self.users.update(user, name=payload.name, timezone=payload.timezone)
        self.audit.create(
            user_id=user.id,
            event_type="auth.profile_updated",
            entity_type="user",
            entity_id=user.id,
            metadata={"timezone": updated.timezone},
        )
        self.db.commit()
        self.db.refresh(updated)
        return UserResponse.model_validate(updated)
