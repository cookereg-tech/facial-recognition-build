"""Data retention: purge records past the configured retention period (default 5y)."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.logging import get_logger
from app.models.customer import Customer
from app.models.detection import DetectionEvent
from app.services import audit, storage
from app.services.audit import AuditAction

log = get_logger("crs.retention")


def purge_expired(db: Session, *, actor_user_id: str | None = None, ip: str | None = None) -> int:
    """Delete customers and detection events older than the retention horizon.

    Returns the number of customers purged. Each customer deletion is audited; the
    recognition index is rebuilt by the caller's next reload.
    """
    cutoff = datetime.now(UTC) - timedelta(days=365 * settings.retention_years)

    # Expired detection events (these are not personal profiles, just sightings).
    db.query(DetectionEvent).filter(DetectionEvent.created_at < cutoff).delete(
        synchronize_session=False
    )

    expired = db.execute(
        select(Customer).where(Customer.created_at < cutoff)
    ).scalars().all()
    count = 0
    for customer in expired:
        for photo in customer.photos:
            storage.delete(photo.storage_path)
        audit.record(
            db, action=AuditAction.RETENTION_PURGE, user_id=actor_user_id, ip_address=ip,
            target_type="customer", target_id=customer.id,
            detail={"reason": "retention_expired", "cutoff": cutoff.isoformat()},
            commit=False,
        )
        db.delete(customer)
        count += 1

    db.commit()
    log.info("retention_purge_complete", purged_customers=count)
    return count
