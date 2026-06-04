"""Central audit-logging helper. Call ``record`` for every privacy/security action."""

from __future__ import annotations

from sqlalchemy.orm import Session

from app.models.audit import AuditLog


class AuditAction:
    LOGIN = "user.login"
    LOGIN_FAILED = "user.login_failed"
    LOGOUT = "user.logout"
    TOKEN_REFRESH = "user.token_refresh"
    MATCH_VIEWED = "detection.viewed"
    MATCH_CONFIRMED = "detection.confirmed"
    CUSTOMER_CREATED = "customer.created"
    CUSTOMER_UPDATED = "customer.updated"
    CUSTOMER_DELETED = "customer.deleted"
    CONSENT_COLLECTED = "consent.collected"
    CONSENT_WITHDRAWN = "consent.withdrawn"
    DATA_EXPORTED = "data.exported"
    CONFIG_CHANGED = "system.config_changed"
    USER_CREATED = "admin.user_created"
    USER_UPDATED = "admin.user_updated"
    USER_DELETED = "admin.user_deleted"
    RETENTION_PURGE = "system.retention_purge"


def record(
    db: Session,
    *,
    action: str,
    user_id: str | None = None,
    target_type: str | None = None,
    target_id: str | None = None,
    ip_address: str | None = None,
    user_agent: str | None = None,
    detail: dict | None = None,
    note: str | None = None,
    commit: bool = True,
) -> AuditLog:
    entry = AuditLog(
        user_id=user_id,
        action=action,
        target_type=target_type,
        target_id=target_id,
        ip_address=ip_address,
        user_agent=user_agent,
        detail=detail,
        note=note,
    )
    db.add(entry)
    if commit:
        db.commit()
    return entry
