"""Shared FastAPI dependencies: DB session, current user, RBAC guards, client metadata."""

from __future__ import annotations

from collections.abc import Callable

import jwt
from fastapi import Depends, Header, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.core.security import decode_token
from app.db.session import get_db
from app.models.role import RoleName
from app.models.user import User

_bearer = HTTPBearer(auto_error=False)


def get_client_ip(request: Request) -> str:
    # Honour X-Forwarded-For from the TLS reverse proxy, else peer address.
    xff = request.headers.get("x-forwarded-for")
    if xff:
        return xff.split(",")[0].strip()
    return request.client.host if request.client else "unknown"


def get_current_user(
    creds: HTTPAuthorizationCredentials | None = Depends(_bearer),
    db: Session = Depends(get_db),
) -> User:
    if creds is None:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Not authenticated")
    try:
        payload = decode_token(creds.credentials, expected_type="access")
    except jwt.PyJWTError as exc:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Invalid token") from exc
    user = db.get(User, payload.get("sub"))
    if user is None or not user.is_active:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "User inactive or not found")
    return user


def require_role(*roles: RoleName) -> Callable[..., User]:
    allowed = {r.value for r in roles}

    def _guard(user: User = Depends(get_current_user)) -> User:
        if user.role_name not in allowed:
            raise HTTPException(
                status.HTTP_403_FORBIDDEN, "Insufficient privileges for this action"
            )
        return user

    return _guard


# Convenience guards.
require_staff = require_role(RoleName.STAFF, RoleName.ADMIN)
require_admin = require_role(RoleName.ADMIN)


def get_user_agent(user_agent: str | None = Header(default=None)) -> str | None:
    return user_agent[:256] if user_agent else None
