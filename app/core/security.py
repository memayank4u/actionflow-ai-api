from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Any
from uuid import UUID

import jwt
from pwdlib import PasswordHash

from app.core.config import get_settings
from app.core.exceptions import UnauthorizedError

_password_hash = PasswordHash.recommended()


def hash_password(plain_password: str) -> str:
    """Hash a password using Argon2id."""
    return _password_hash.hash(plain_password)


def verify_password(plain_password: str, password_hash: str) -> bool:
    """Verify a plain password against its stored hash."""
    return _password_hash.verify(plain_password, password_hash)


def create_access_token(user_id: UUID) -> str:
    """Mint a signed HS256 JWT access token scoped to user_id."""
    settings = get_settings()
    now = datetime.now(timezone.utc)
    expires = now + timedelta(minutes=settings.jwt_expire_minutes)
    payload: dict[str, Any] = {
        "sub": str(user_id),
        "iat": int(now.timestamp()),
        "exp": int(expires.timestamp()),
    }
    return jwt.encode(payload, settings.jwt_secret_key, algorithm=settings.jwt_algorithm)


def decode_access_token(token: str) -> UUID:
    """Decode and validate a JWT bearer token, returning the subject UUID."""
    settings = get_settings()
    try:
        payload = jwt.decode(
            token,
            settings.jwt_secret_key,
            algorithms=[settings.jwt_algorithm],
        )
        sub = payload.get("sub")
        if not sub:
            raise UnauthorizedError("Invalid authentication token")
        return UUID(str(sub))
    except (jwt.PyJWTError, ValueError) as exc:
        raise UnauthorizedError("Invalid or expired authentication token") from exc
