"""Idempotent seed: ensure the Staff/Admin roles and the bootstrap admin user exist.

Run after migrations:  python -m app.seed
"""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.logging import configure_logging, get_logger
from app.core.security import hash_password
from app.db.session import session_scope
from app.models.role import Role, RoleName
from app.models.user import User

log = get_logger("crs.seed")


def ensure_roles(db: Session) -> dict[str, Role]:
    roles: dict[str, Role] = {}
    for name in (RoleName.STAFF, RoleName.ADMIN):
        role = db.execute(select(Role).where(Role.name == name.value)).scalar_one_or_none()
        if role is None:
            role = Role(name=name.value, description=f"{name.value} role")
            db.add(role)
            db.flush()
        roles[name.value] = role
    return roles


def ensure_admin(db: Session, admin_role: Role) -> None:
    existing = db.execute(
        select(User).where(User.email == settings.seed_admin_email)
    ).scalar_one_or_none()
    if existing is not None:
        return
    db.add(
        User(
            email=settings.seed_admin_email,
            full_name="Bootstrap Admin",
            password_hash=hash_password(settings.seed_admin_password),
            role_id=admin_role.id,
        )
    )
    log.info("seed_admin_created", email=settings.seed_admin_email)


def main() -> None:
    configure_logging(settings.debug)
    with session_scope() as db:
        roles = ensure_roles(db)
        ensure_admin(db, roles[RoleName.ADMIN.value])
    log.info("seed_complete")


if __name__ == "__main__":
    main()
