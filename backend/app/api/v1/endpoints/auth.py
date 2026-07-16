"""Authentication and account management endpoints."""

from __future__ import annotations

from datetime import datetime, timezone
from hashlib import sha256

from fastapi import APIRouter, Depends, Header, Request, Response, status

from app.api.v1._shared import (
    RegisterRequest,
    LoginRequest,
    DeleteAccountRequest,
    auth_rate_limit,
    current_user,
    data,
    store_from,
    user_to_data,
)
from app.core.config import get_settings
from app.core.errors import AppError
from app.core.security import (
    create_access_token,
    create_refresh_token,
    decode_refresh_token,
    hash_password,
    verify_password,
)
from app.domains.users.models import UserRecord

router = APIRouter()


@router.post("/auth/register", status_code=status.HTTP_201_CREATED)
def register(
    request: Request, payload: RegisterRequest,
    _rate_limit: None = Depends(auth_rate_limit),
) -> dict[str, object]:
    try:
        user = store_from(request).create_user(
            email=payload.email, password_hash=hash_password(payload.password),
            display_name=payload.display_name, birth_year=payload.birth_year,
        )
    except ValueError as exc:
        raise AppError(code="email_taken", message="Email is already registered", status_code=409) from exc
    settings = get_settings()
    access_token = create_access_token(user_id=user.id, settings=settings)
    refresh_token_str = create_refresh_token(user_id=user.id, settings=settings)
    refresh_payload = decode_refresh_token(refresh_token_str, settings)
    store_from(request).create_refresh_token(
        user_id=user.id, jti=refresh_payload["jti"],
        hashed_token=sha256(refresh_token_str.encode()).hexdigest(),
        expires_at=datetime.fromtimestamp(refresh_payload["exp"], tz=timezone.utc),
    )
    return data({"user": user_to_data(user), "access_token": access_token,
                 "refresh_token": refresh_token_str, "token_type": "bearer"})


@router.post("/auth/login")
def login(
    request: Request, payload: LoginRequest,
    _rate_limit: None = Depends(auth_rate_limit),
) -> dict[str, object]:
    user = store_from(request).get_user_by_email(payload.email)
    if not user or not verify_password(payload.password, user.password_hash):
        raise AppError(code="invalid_credentials", message="Email or password is incorrect", status_code=401)
    settings = get_settings()
    access_token = create_access_token(user_id=user.id, settings=settings)
    refresh_token_str = create_refresh_token(user_id=user.id, settings=settings)
    refresh_payload = decode_refresh_token(refresh_token_str, settings)
    store_from(request).create_refresh_token(
        user_id=user.id, jti=refresh_payload["jti"],
        hashed_token=sha256(refresh_token_str.encode()).hexdigest(),
        expires_at=datetime.fromtimestamp(refresh_payload["exp"], tz=timezone.utc),
    )
    return data({"user": user_to_data(user), "access_token": access_token,
                 "refresh_token": refresh_token_str, "token_type": "bearer"})


@router.post("/auth/refresh")
def refresh(request: Request, authorization: str | None = Header(default=None)) -> dict[str, object]:
    if not authorization or not authorization.startswith("Bearer "):
        raise AppError(code="not_authenticated", message="Refresh token required", status_code=401)
    refresh_token_str = authorization.removeprefix("Bearer ").strip()
    settings = get_settings()
    rt_payload = decode_refresh_token(refresh_token_str, settings)
    store = store_from(request)
    if store.is_token_revoked(jti=rt_payload["jti"]):
        raise AppError(code="refresh_token_revoked", message="Refresh token has been revoked", status_code=401)
    user_id = rt_payload["sub"]
    user = store.get_user(user_id)
    if not user:
        raise AppError(code="not_authenticated", message="User not found", status_code=401)
    new_access = create_access_token(user_id=user_id, settings=settings)
    new_refresh = create_refresh_token(user_id=user_id, settings=settings)
    new_rt_payload = decode_refresh_token(new_refresh, settings)
    store.create_refresh_token(
        user_id=user_id, jti=new_rt_payload["jti"],
        hashed_token=sha256(new_refresh.encode()).hexdigest(),
        expires_at=datetime.fromtimestamp(new_rt_payload["exp"], tz=timezone.utc),
    )
    store.revoke_refresh_token(jti=rt_payload["jti"])
    return data({"access_token": new_access, "refresh_token": new_refresh, "token_type": "bearer"})


@router.post("/auth/logout")
def logout(request: Request, user: UserRecord = Depends(current_user)) -> dict[str, object]:
    store_from(request).invalidate_user_tokens(user_id=user.id)
    return data({"message": "Logged out successfully"})


@router.get("/me")
def me(user: UserRecord = Depends(current_user)) -> dict[str, object]:
    return data(user_to_data(user))


@router.delete("/me", status_code=status.HTTP_204_NO_CONTENT)
def delete_account(
    request: Request, payload: DeleteAccountRequest,
    user: UserRecord = Depends(current_user),
) -> Response:
    if payload.confirm != "DELETE":
        raise AppError(code="validation_error", message="Confirmation must be the string 'DELETE'",
                       status_code=422, details=[{"field": "confirm", "message": "must equal 'DELETE'"}])
    store = store_from(request)
    store.write_audit(user_id=user.id, action="delete_account", resource_type="user", resource_id=user.id)
    store.delete_user(user.id)
    return Response(status_code=204)
