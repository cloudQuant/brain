from __future__ import annotations

from datetime import timezone, datetime, timedelta
from hashlib import sha256
from uuid import uuid4

import bcrypt
import jwt

from app.core.config import Settings
from app.core.errors import AppError


def hash_password(password: str) -> str:
    return bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")


def verify_password(password: str, password_hash: str) -> bool:
    # Malformed hashes (corrupt data, wrong column) must not leak a 500; treat
    # as a failed verification so the caller returns a clean 401 (NFR-9).
    try:
        return bcrypt.checkpw(password.encode("utf-8"), password_hash.encode("utf-8"))
    except (ValueError, TypeError):
        return False


def create_access_token(*, user_id: str, settings: Settings) -> str:
    now = datetime.now(timezone.utc)
    payload = {
        "sub": user_id,
        "type": "access",
        "iat": int(now.timestamp()),
        "exp": int((now + timedelta(minutes=settings.access_token_minutes)).timestamp()),
    }
    return jwt.encode(payload, settings.jwt_secret, algorithm=settings.jwt_algorithm)


def create_refresh_token(*, user_id: str, settings: Settings) -> str:
    """Create a long-lived refresh token (EPIC-3)."""
    now = datetime.now(timezone.utc)
    expiry_days = getattr(settings, "refresh_token_days", 7)
    payload = {
        "sub": user_id,
        "type": "refresh",
        "jti": uuid4().hex,
        "iat": int(now.timestamp()),
        "exp": int((now + timedelta(days=expiry_days)).timestamp()),
    }
    return jwt.encode(payload, settings.jwt_secret, algorithm=settings.jwt_algorithm)


def decode_access_token(token: str, settings: Settings) -> str:
    try:
        payload = jwt.decode(token, settings.jwt_secret, algorithms=[settings.jwt_algorithm])
    except jwt.ExpiredSignatureError as exc:
        raise AppError(
            code="token_expired",
            message="Access token expired",
            status_code=401,
        ) from exc
    except jwt.PyJWTError as exc:
        raise AppError(
            code="invalid_token",
            message="Invalid access token",
            status_code=401,
        ) from exc

    if payload.get("type") != "access" or not payload.get("sub"):
        raise AppError(
            code="invalid_token",
            message="Invalid access token",
            status_code=401,
        )
    return str(payload["sub"])


def decode_refresh_token(token: str, settings: Settings) -> dict:
    """Decode and validate a refresh token payload."""
    try:
        payload = jwt.decode(token, settings.jwt_secret, algorithms=[settings.jwt_algorithm])
    except jwt.ExpiredSignatureError as exc:
        raise AppError(
            code="refresh_token_expired",
            message="Refresh token expired",
            status_code=401,
        ) from exc
    except jwt.PyJWTError as exc:
        raise AppError(
            code="invalid_refresh_token",
            message="Invalid refresh token",
            status_code=401,
        ) from exc

    if payload.get("type") != "refresh":
        raise AppError(
            code="invalid_token_type",
            message="Token is not a refresh token",
            status_code=401,
        )
    return payload
