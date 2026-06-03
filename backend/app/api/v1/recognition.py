"""Recognition endpoints: detection feed, view, confirm, and on-demand identify."""

from __future__ import annotations

from fastapi import (
    APIRouter,
    Depends,
    File,
    Header,
    HTTPException,
    Query,
    Request,
    UploadFile,
    status,
)
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import get_client_ip, require_staff
from app.api.v1.ws import manager
from app.core.config import settings
from app.db.session import get_db
from app.models.customer import Customer
from app.models.detection import DetectionEvent
from app.models.user import User
from app.recognition.embedder import get_embedder
from app.recognition.engine import engine
from app.schemas.detection import (
    ConfirmMatchRequest,
    DetectionOut,
    IdentifyResult,
)
from app.services import audit
from app.services.audit import AuditAction
from app.services.detection import (
    TIER_WARNINGS,
    build_detection_payload,
    create_detection_event,
)

router = APIRouter()


@router.get("/detections", response_model=list[DetectionOut])
def recent_detections(
    db: Session = Depends(get_db),
    user: User = Depends(require_staff),
    limit: int = Query(default=25, le=100),
    status_filter: str | None = Query(default=None, alias="status"),
) -> list[DetectionOut]:
    stmt = select(DetectionEvent).order_by(DetectionEvent.created_at.desc())
    if status_filter:
        stmt = stmt.where(DetectionEvent.status == status_filter)
    stmt = stmt.limit(limit)
    events = db.execute(stmt).scalars().all()
    return [DetectionOut(**build_detection_payload(db, e)) for e in events]


@router.get("/detections/{detection_id}", response_model=DetectionOut)
def view_detection(
    request: Request,
    detection_id: str,
    db: Session = Depends(get_db),
    user: User = Depends(require_staff),
) -> DetectionOut:
    event = db.get(DetectionEvent, detection_id)
    if event is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Detection not found")
    audit.record(
        db, action=AuditAction.MATCH_VIEWED, user_id=user.id,
        ip_address=get_client_ip(request), target_type="detection", target_id=event.id,
    )
    return DetectionOut(**build_detection_payload(db, event))


@router.post("/detections/{detection_id}/confirm", response_model=DetectionOut)
def confirm_match(
    request: Request,
    detection_id: str,
    body: ConfirmMatchRequest,
    db: Session = Depends(get_db),
    user: User = Depends(require_staff),
) -> DetectionOut:
    """Staff confirms a detection against a customer (the suggested match or a manual
    override). This is the human decision step the whole system defers to."""
    event = db.get(DetectionEvent, detection_id)
    if event is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Detection not found")
    customer = db.get(Customer, body.customer_id)
    if customer is None or customer.is_deleted:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Customer not found")

    event.confirmed = True
    event.confirmed_customer_id = customer.id
    event.confirmed_by_user_id = user.id
    audit.record(
        db, action=AuditAction.MATCH_CONFIRMED, user_id=user.id,
        ip_address=get_client_ip(request), target_type="detection", target_id=event.id,
        detail={
            "confirmed_customer_id": customer.id,
            "suggested_customer_id": event.matched_customer_id,
            "override": customer.id != event.matched_customer_id,
            "score": round(event.score, 4),
        },
        commit=False,
    )
    db.commit()
    db.refresh(event)
    return DetectionOut(**build_detection_payload(db, event))


@router.post("/internal/broadcast", include_in_schema=False)
async def internal_broadcast(
    detection_id: str,
    db: Session = Depends(get_db),
    x_worker_token: str | None = Header(default=None),
) -> dict[str, bool]:
    """Internal: the camera worker calls this (with the shared worker token) to push a
    freshly-stored detection to connected dashboards over WebSocket."""
    if not x_worker_token or x_worker_token != settings.worker_ingest_token:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Invalid worker token")
    event = db.get(DetectionEvent, detection_id)
    if event is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Detection not found")
    await manager.broadcast(build_detection_payload(db, event))
    return {"broadcast": True}


@router.post("/identify", response_model=IdentifyResult)
async def identify(
    request: Request,
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    user: User = Depends(require_staff),
) -> IdentifyResult:
    """On-demand single-frame identification (e.g. a consenting self-test / check-in).

    Generates an embedding, searches the index, records a detection event, and returns
    the suggestion + any tier warning. Never returns the embedding.
    """
    data = await file.read()
    faces = get_embedder().embed_image_bytes(data)
    if not faces:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "No face detected")

    engine.ensure_loaded(db)
    face = max(faces, key=lambda f: f.det_score)
    result = engine.identify(face.embedding)
    event = create_detection_event(db, result, camera_id="ondemand", commit=False)

    audit.record(
        db, action=AuditAction.MATCH_VIEWED, user_id=user.id,
        ip_address=get_client_ip(request), target_type="detection", target_id=event.id,
        detail={"source": "identify"}, commit=False,
    )
    db.commit()
    db.refresh(event)

    customer = (
        db.get(Customer, result.customer_id) if result.customer_id else None
    )
    return IdentifyResult(
        status=result.status.value,
        score=round(result.score, 4),
        confidence_pct=result.confidence_pct,
        matched_customer_id=result.customer_id,
        matched_customer_name=customer.full_name if customer else None,
        detection_id=event.id,
        warning=TIER_WARNINGS.get(result.status),
    )
