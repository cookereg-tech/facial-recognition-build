"""Authentication endpoints: login, refresh, logout, current user.

NOTE: this module intentionally does NOT use ``from __future__ import annotations``.
The slowapi ``@limiter.limit`` decorator wraps the endpoint; with stringised
annotations FastAPI would resolve request-body types against slowapi's module globals
(not ours) and misclassify the body as a query parameter. Concrete annotations avoid that.
"""

from datetime import UTC, datetime

import jwt
from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import get_client_ip, get_current_user, get_user_agent
from app.core.config import settings
from app.core.rate_limit import limiter
from app.core.security import (
    create_token,
    decode_token,
    hash_password,
    needs_rehash,
    verify_password,
)
from app.db.session import get_db
from app.models.refresh_token import RefreshToken
from app.models.user import User
from app.schemas.auth import (
    CurrentUser,
    LoginRequest,
    RefreshRequest,
    TokenResponse,
)
from app.services import audit
from app.services.audit import AuditAction

router = APIRouter()


def _issue_tokens(db: Session, user: User) -> TokenResponse:
    access, _ = create_token(user.id, "access", role=user.role_name)
    refresh, jti = create_token(user.id, "refresh", role=user.role_name)
    payload = decode_token(refresh, expected_type="refresh")
    db.add(
        RefreshToken(
            jti=jti,
            user_id=user.id,
            expires_at=datetime.fromtimestamp(payload["exp"], tz=UTC),
        )
    )
    return TokenResponse(
        access_token=access,
        refresh_token=refresh,
        expires_in=settings.access_token_ttl_minutes * 60,
    )


@router.post("/login", response_model=TokenResponse)
@limiter.limit(settings.rate_limit_login)
def login(
    request: Request,
    body: LoginRequest,
    db: Session = Depends(get_db),
    user_agent: str | None = Depends(get_user_agent),
) -> TokenResponse:
    ip = get_client_ip(request)
    user = db.execute(select(User).where(User.email == body.email)).scalar_one_or_none()
    # Constant-ish work whether or not the user exists; generic error message.
    if user is None or not verify_password(body.password, user.password_hash):
        audit.record(
            db, action=AuditAction.LOGIN_FAILED, ip_address=ip, user_agent=user_agent,
            detail={"email": body.email},
        )
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Invalid credentials")
    if not user.is_active:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Account disabled")

    if needs_rehash(user.password_hash):
        user.password_hash = hash_password(body.password)

    tokens = _issue_tokens(db, user)
    audit.record(
        db, action=AuditAction.LOGIN, user_id=user.id, ip_address=ip,
        user_agent=user_agent, target_type="user", target_id=user.id, commit=False,
    )
    db.commit()
    return tokens


@router.post("/refresh", response_model=TokenResponse)
@limiter.limit(settings.rate_limit_login)
def refresh(
    request: Request,
    body: RefreshRequest,
    db: Session = Depends(get_db),
) -> TokenResponse:
    try:
        payload = decode_token(body.refresh_token, expected_type="refresh")
    except jwt.PyJWTError as exc:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Invalid refresh token") from exc

    stored = db.execute(
        select(RefreshToken).where(RefreshToken.jti == payload["jti"])
    ).scalar_one_or_none()
    if stored is None or stored.revoked:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Refresh token revoked")

    user = db.get(User, payload["sub"])
    if user is None or not user.is_active:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "User inactive")

    # Rotate: revoke the presented token, issue a fresh pair.
    stored.revoked = True
    tokens = _issue_tokens(db, user)
    audit.record(
        db, action=AuditAction.TOKEN_REFRESH, user_id=user.id,
        ip_address=get_client_ip(request), target_type="user", target_id=user.id,
        commit=False,
    )
    db.commit()
    return tokens


@router.post("/logout")
def logout(
    request: Request,
    body: RefreshRequest,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> dict[str, str]:
    try:
        payload = decode_token(body.refresh_token, expected_type="refresh")
        stored = db.execute(
            select(RefreshToken).where(RefreshToken.jti == payload["jti"])
        ).scalar_one_or_none()
        if stored is not None:
            stored.revoked = True
    except jwt.PyJWTError:
        pass  # logging out with an already-invalid token is a no-op
    audit.record(
        db, action=AuditAction.LOGOUT, user_id=user.id,
        ip_address=get_client_ip(request), target_type="user", target_id=user.id,
    )
    return {"detail": "logged out"}


@router.get("/me", response_model=CurrentUser)
def me(user: User = Depends(get_current_user)) -> CurrentUser:
    return CurrentUser(
        id=user.id, email=user.email, full_name=user.full_name,
        role=user.role_name, is_active=user.is_active,
    )
