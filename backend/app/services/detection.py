"""Detection persistence + dashboard payload assembly.

Shared by the on-demand identify endpoint and the camera worker. Produces a
``DetectionEvent`` row and a frontend-safe dict (no embeddings, ever).
"""

from __future__ import annotations

from sqlalchemy.orm import Session

from app.models.customer import Customer
from app.models.detection import DetectionEvent
from app.recognition.engine import MatchResult, MatchStatus

# Warnings surfaced to staff per tier (decision-support, not authority).
TIER_WARNINGS = {
    MatchStatus.POSSIBLE: "Confidence is below preferred threshold. Please verify identity.",
    MatchStatus.LOW_CONFIDENCE: (
        "This match is unreliable and must not be trusted without verification."
    ),
}


def _primary_photo(customer: Customer | None) -> str | None:
    if customer and customer.photos:
        return customer.photos[0].storage_path
    return None


def build_detection_payload(db: Session, event: DetectionEvent) -> dict:
    """Frontend-safe representation of a detection event."""
    customer = (
        db.get(Customer, event.matched_customer_id)
        if event.matched_customer_id
        else None
    )
    status = MatchStatus(event.status)
    return {
        "id": event.id,
        "camera_id": event.camera_id,
        "status": event.status,
        "score": round(event.score, 4),
        "confidence_pct": event.confidence_pct,
        "matched_customer_id": event.matched_customer_id,
        "matched_customer_name": customer.full_name if customer else None,
        "matched_customer_photo": _primary_photo(customer),
        "thumbnail_path": event.thumbnail_path,
        "confirmed": event.confirmed,
        "warning": TIER_WARNINGS.get(status),
        "created_at": event.created_at.isoformat() if event.created_at else None,
    }


def create_detection_event(
    db: Session,
    result: MatchResult,
    *,
    camera_id: str = "cam0",
    thumbnail_path: str | None = None,
    commit: bool = True,
) -> DetectionEvent:
    event = DetectionEvent(
        camera_id=camera_id,
        matched_customer_id=result.customer_id,
        score=result.score,
        confidence_pct=result.confidence_pct,
        status=result.status.value,
        thumbnail_path=thumbnail_path,
    )
    db.add(event)
    if commit:
        db.commit()
        db.refresh(event)
    else:
        db.flush()
    return event
