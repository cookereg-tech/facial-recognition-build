"""Admin endpoints: user management, audit logs, system settings, data export,
retention trigger."""

from __future__ import annotations

import csv
import io
from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from fastapi.responses import StreamingResponse
from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from app.api.deps import get_client_ip, require_admin
from app.core.security import hash_password
from app.db.session import get_db
from app.models.audit import AuditLog
from app.models.refresh_token import RefreshToken
from app.models.role import Role
from app.models.setting import SystemSetting
from app.models.user import User
from app.schemas.admin import (
    AuditLogOut,
    SettingOut,
    SettingUpdate,
    UserCreate,
    UserOut,
    UserUpdate,
)
from app.services import audit
from app.services.audit import AuditAction
from app.services.retention import purge_expired

router = APIRouter()


def _user_out(user: User) -> UserOut:
    return UserOut(
        id=user.id, email=user.email, full_name=user.full_name,
        role=user.role_name, is_active=user.is_active, created_at=user.created_at,
    )


def _admin_count(db: Session) -> int:
    return db.execute(
        select(func.count())
        .select_from(User)
        .join(Role, Role.id == User.role_id)
        .where(Role.name == "admin", User.is_active.is_(True))
    ).scalar_one()


# ----------------------------- User management -----------------------------
@router.post("/users", response_model=UserOut, status_code=status.HTTP_201_CREATED)
def create_user(
    request: Request,
    body: UserCreate,
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin),
) -> UserOut:
    if db.execute(select(User).where(User.email == body.email)).scalar_one_or_none():
        raise HTTPException(status.HTTP_409_CONFLICT, "Email already registered")
    role = db.execute(select(Role).where(Role.name == body.role)).scalar_one_or_none()
    if role is None:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Unknown role")
    user = User(
        email=body.email, full_name=body.full_name,
        password_hash=hash_password(body.password), role_id=role.id,
    )
    db.add(user)
    audit.record(
        db, action=AuditAction.USER_CREATED, user_id=admin.id,
        ip_address=get_client_ip(request), target_type="user", target_id=user.id,
        detail={"role": body.role}, commit=False,
    )
    db.commit()
    db.refresh(user)
    return _user_out(user)


@router.get("/users", response_model=list[UserOut])
def list_users(db: Session = Depends(get_db), admin: User = Depends(require_admin)) -> list[UserOut]:
    users = db.execute(select(User).order_by(User.created_at.desc())).scalars().all()
    return [_user_out(u) for u in users]


@router.patch("/users/{user_id}", response_model=UserOut)
def update_user(
    request: Request,
    user_id: str,
    body: UserUpdate,
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin),
) -> UserOut:
    user = db.get(User, user_id)
    if user is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "User not found")

    if body.email is not None and body.email != user.email:
        clash = db.execute(select(User).where(User.email == body.email)).scalar_one_or_none()
        if clash is not None and clash.id != user.id:
            raise HTTPException(status.HTTP_409_CONFLICT, "Email already registered")
        user.email = body.email
    if body.full_name is not None:
        user.full_name = body.full_name
    if body.password is not None:
        user.password_hash = hash_password(body.password)
    if body.role is not None:
        role = db.execute(select(Role).where(Role.name == body.role)).scalar_one_or_none()
        if role is None:
            raise HTTPException(status.HTTP_400_BAD_REQUEST, "Unknown role")
        # Don't allow demoting the last admin.
        if user.role_name == "admin" and body.role != "admin" and _admin_count(db) <= 1:
            raise HTTPException(status.HTTP_400_BAD_REQUEST, "Cannot demote the last admin")
        user.role_id = role.id
    if body.is_active is not None:
        # Don't allow deactivating the last admin.
        if (
            user.role_name == "admin"
            and body.is_active is False
            and _admin_count(db) <= 1
        ):
            raise HTTPException(status.HTTP_400_BAD_REQUEST, "Cannot deactivate the last admin")
        user.is_active = body.is_active

    audit.record(
        db, action=AuditAction.USER_UPDATED, user_id=admin.id,
        ip_address=get_client_ip(request), target_type="user", target_id=user.id,
        commit=False,
    )
    db.commit()
    db.refresh(user)
    return _user_out(user)


@router.delete("/users/{user_id}")
def delete_user(
    request: Request,
    user_id: str,
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin),
) -> dict[str, str]:
    """Delete a staff/admin account. Cannot delete yourself or the last admin."""
    user = db.get(User, user_id)
    if user is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "User not found")
    if user.id == admin.id:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "You cannot delete your own account")
    if user.role_name == "admin" and _admin_count(db) <= 1:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Cannot delete the last admin account")

    # Revoke/remove the user's refresh tokens so no FK dangles.
    db.execute(delete(RefreshToken).where(RefreshToken.user_id == user.id))
    audit.record(
        db, action=AuditAction.USER_DELETED, user_id=admin.id,
        ip_address=get_client_ip(request), target_type="user", target_id=user.id,
        detail={"email": user.email, "role": user.role_name}, commit=False,
    )
    db.delete(user)
    db.commit()
    return {"detail": "deleted"}


# ----------------------------- Audit logs -----------------------------
@router.get("/audit-logs", response_model=list[AuditLogOut])
def list_audit_logs(
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin),
    action: str | None = Query(default=None),
    target_id: str | None = Query(default=None),
    limit: int = Query(default=100, le=500),
    offset: int = Query(default=0, ge=0),
) -> list[AuditLogOut]:
    stmt = select(AuditLog).order_by(AuditLog.created_at.desc())
    if action:
        stmt = stmt.where(AuditLog.action == action)
    if target_id:
        stmt = stmt.where(AuditLog.target_id == target_id)
    stmt = stmt.limit(limit).offset(offset)
    return [AuditLogOut.model_validate(a) for a in db.execute(stmt).scalars().all()]


# ----------------------------- System settings -----------------------------
@router.get("/settings", response_model=list[SettingOut])
def list_settings(db: Session = Depends(get_db), admin: User = Depends(require_admin)) -> list[SettingOut]:
    rows = db.execute(select(SystemSetting)).scalars().all()
    return [SettingOut.model_validate(r) for r in rows]


@router.put("/settings/{key}", response_model=SettingOut)
def upsert_setting(
    request: Request,
    key: str,
    body: SettingUpdate,
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin),
) -> SettingOut:
    row = db.execute(select(SystemSetting).where(SystemSetting.key == key)).scalar_one_or_none()
    if row is None:
        row = SystemSetting(key=key, value=body.value)
        db.add(row)
    else:
        row.value = body.value
    audit.record(
        db, action=AuditAction.CONFIG_CHANGED, user_id=admin.id,
        ip_address=get_client_ip(request), target_type="setting", target_id=key,
        detail={"key": key}, commit=False,
    )
    db.commit()
    db.refresh(row)
    return SettingOut.model_validate(row)


# ----------------------------- Data export -----------------------------
@router.get("/export/customers")
def export_customers(
    request: Request,
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin),
) -> StreamingResponse:
    """CSV export of customer metadata (NO embeddings). Audited."""
    from app.models.customer import Customer

    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(["id", "full_name", "consent_status", "created_at", "num_photos"])
    for c in db.execute(select(Customer).where(Customer.is_deleted.is_(False))).scalars():
        writer.writerow([c.id, c.full_name, c.consent_status, c.created_at, len(c.photos)])
    buf.seek(0)

    audit.record(
        db, action=AuditAction.DATA_EXPORTED, user_id=admin.id,
        ip_address=get_client_ip(request), target_type="customer", target_id="*",
    )
    return StreamingResponse(
        iter([buf.getvalue()]),
        media_type="text/csv",
        headers={"Content-Disposition": "attachment; filename=customers.csv"},
    )


# ----------------------------- Retention -----------------------------
@router.post("/retention/run")
def run_retention(
    request: Request,
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin),
) -> dict[str, int | str]:
    """Manually trigger the retention purge (also runs automatically daily)."""
    purged = purge_expired(db, actor_user_id=admin.id, ip=get_client_ip(request))
    return {"purged_customers": purged, "ran_at": datetime.utcnow().isoformat()}
