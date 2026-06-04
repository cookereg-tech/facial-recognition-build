"""Recognition endpoints: detection feed, view, confirm, live face boxes, identify,
and the adjustable detection-rate setting."""

from __future__ import annotations

from fastapi import (
    APIRouter,
    Depends,
    File,
    Form,
    Header,
    HTTPException,
    Query,
    Request,
    UploadFile,
    status,
)
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import get_client_ip, require_admin, require_staff
from app.api.v1.ws import manager
from app.core.config import settings
from app.db.session import get_db
from app.models.customer import Customer
from app.models.detection import DetectionEvent
from app.models.setting import SystemSetting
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

_MAX_FPS_KEY = "detect_max_fps"
_DEFAULT_MAX_FPS = 4
_FPS_CEILING = 15  # hard upper bound even an admin cannot exceed


class RecognitionSettingsUpdate(BaseModel):
    detect_max_fps: float = Field(ge=0.5, le=_FPS_CEILING)


def _get_max_fps(db: Session) -> float:
    row = db.execute(
        select(SystemSetting).where(SystemSetting.key == _MAX_FPS_KEY)
    ).scalar_one_or_none()
    if row and isinstance(row.value, dict):
        try:
            return float(row.value.get("value", _DEFAULT_MAX_FPS))
        except (TypeError, ValueError):
            pass
    return float(_DEFAULT_MAX_FPS)


def _iou(a: tuple, b: tuple) -> float:
    ax1, ay1, ax2, ay2 = a
    bx1, by1, bx2, by2 = b
    ix1, iy1 = max(ax1, bx1), max(ay1, by1)
    ix2, iy2 = min(ax2, bx2), min(ay2, by2)
    iw, ih = max(0.0, ix2 - ix1), max(0.0, iy2 - iy1)
    inter = iw * ih
    if inter <= 0:
        return 0.0
    area_a = max(0.0, (ax2 - ax1)) * max(0.0, (ay2 - ay1))
    area_b = max(0.0, (bx2 - bx1)) * max(0.0, (by2 - by1))
    denom = area_a + area_b - inter
    return inter / denom if denom > 0 else 0.0


@router.get("/settings")
def recognition_settings(
    db: Session = Depends(get_db),
    user: User = Depends(require_staff),
) -> dict[str, float]:
    """Staff-readable recognition settings (the admin-set maximum detection rate)."""
    return {"detect_max_fps": _get_max_fps(db)}


@router.put("/settings")
def update_recognition_settings(
    request: Request,
    body: RecognitionSettingsUpdate,
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin),
) -> dict[str, float]:
    """Admin-only: set the maximum live detection rate (frames/sec)."""
    fps = max(0.5, min(_FPS_CEILING, body.detect_max_fps))
    row = db.execute(
        select(SystemSetting).where(SystemSetting.key == _MAX_FPS_KEY)
    ).scalar_one_or_none()
    if row is None:
        row = SystemSetting(key=_MAX_FPS_KEY, value={"value": fps})
        db.add(row)
    else:
        row.value = {"value": fps}
    audit.record(
        db, action=AuditAction.CONFIG_CHANGED, user_id=admin.id,
        ip_address=get_client_ip(request), target_type="setting", target_id=_MAX_FPS_KEY,
        detail={"detect_max_fps": fps}, commit=False,
    )
    db.commit()
    return {"detect_max_fps": fps}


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
    if not x_worker_token or x_worker_token != settings.worker_ingest_token:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Invalid worker token")
    event = db.get(DetectionEvent, detection_id)
    if event is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Detection not found")
    await manager.broadcast(build_detection_payload(db, event))
    return {"broadcast": True}


@router.post("/detect")
async def detect_faces(
    file: UploadFile = File(...),
    user: User = Depends(require_staff),
) -> dict[str, list[dict]]:
    """Return bounding boxes for every face in a frame (for the live overlay)."""
    data = await file.read()
    faces = get_embedder().embed_image_bytes(data)
    return {
        "faces": [
            {"bbox": [int(v) for v in f.bbox], "score": round(float(f.det_score), 3)}
            for f in faces
        ]
    }


@router.post("/identify", response_model=IdentifyResult)
async def identify(
    request: Request,
    file: UploadFile = File(...),
    bx1: float = Form(default=-1.0),
    by1: float = Form(default=-1.0),
    bx2: float = Form(default=-1.0),
    by2: float = Form(default=-1.0),
    db: Session = Depends(get_db),
    user: User = Depends(require_staff),
) -> IdentifyResult:
    """Identify a single face. If a target box is supplied, the face with the best
    overlap is used; otherwise the most prominent face is used."""
    data = await file.read()
    faces = get_embedder().embed_image_bytes(data)
    if not faces:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "No face detected")

    if bx1 >= 0 and bx2 > bx1 and by2 > by1:
        target = (bx1, by1, bx2, by2)
        face = max(faces, key=lambda f: _iou(f.bbox, target))
    else:
        face = max(faces, key=lambda f: f.det_score)

    engine.ensure_loaded(db)
    result = engine.identify(face.embedding)
    event = create_detection_event(db, result, camera_id="ondemand", commit=False)

    audit.record(
        db, action=AuditAction.MATCH_VIEWED, user_id=user.id,
        ip_address=get_client_ip(request), target_type="detection", target_id=event.id,
        detail={"source": "identify"}, commit=False,
    )
    db.commit()
    db.refresh(event)

    customer = db.get(Customer, result.customer_id) if result.customer_id else None
    return IdentifyResult(
        status=result.status.value,
        score=round(result.score, 4),
        confidence_pct=result.confidence_pct,
        matched_customer_id=result.customer_id,
        matched_customer_name=customer.full_name if customer else None,
        detection_id=event.id,
        warning=TIER_WARNINGS.get(result.status),
    )
