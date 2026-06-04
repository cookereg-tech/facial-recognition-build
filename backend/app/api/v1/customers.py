"""Customer CRUD, photo enrolment/removal, and full deletion (right-to-erasure)."""

from __future__ import annotations

from fastapi import (
    APIRouter,
    Depends,
    File,
    HTTPException,
    Query,
    Request,
    UploadFile,
    status,
)
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.api.deps import get_client_ip, require_admin, require_staff
from app.core.encryption import decrypt_str, encrypt_str
from app.db.session import get_db
from app.models.consent import ConsentRecord
from app.models.customer import ConsentStatus, Customer
from app.models.embedding import FaceEmbedding
from app.models.photo import CustomerPhoto
from app.models.user import User
from app.recognition.engine import engine
from app.schemas.customer import (
    CustomerCreate,
    CustomerDetail,
    CustomerSummary,
    CustomerUpdate,
)
from app.services import audit, storage
from app.services.audit import AuditAction
from app.services.enrollment import NoFaceDetected, add_photo_with_embedding

router = APIRouter()

_MAX_PHOTO_BYTES = 10 * 1024 * 1024


def _decrypt_optional(blob: bytes | None) -> str | None:
    return decrypt_str(blob) if blob else None


def _to_detail(customer: Customer) -> CustomerDetail:
    detail = CustomerDetail.model_validate(customer)
    detail.email = _decrypt_optional(customer.email_encrypted)
    detail.phone = _decrypt_optional(customer.phone_encrypted)
    detail.notes = _decrypt_optional(customer.notes_encrypted)
    return detail


@router.post("", response_model=CustomerDetail, status_code=status.HTTP_201_CREATED)
def create_customer(
    request: Request,
    body: CustomerCreate,
    db: Session = Depends(get_db),
    user: User = Depends(require_staff),
) -> CustomerDetail:
    consent = db.get(ConsentRecord, body.consent_id)
    if consent is None:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Consent record not found")
    if consent.customer_id is not None:
        raise HTTPException(status.HTTP_409_CONFLICT, "Consent already bound to a customer")
    if not consent.is_active:
        raise HTTPException(status.HTTP_409_CONFLICT, "Consent has been withdrawn")

    customer = Customer(
        full_name=body.full_name,
        consent_status=ConsentStatus.ACTIVE.value,
        email_encrypted=encrypt_str(body.email) if body.email else None,
        phone_encrypted=encrypt_str(body.phone) if body.phone else None,
        notes_encrypted=encrypt_str(body.notes) if body.notes else None,
    )
    db.add(customer)
    db.flush()
    consent.customer_id = customer.id

    audit.record(
        db, action=AuditAction.CUSTOMER_CREATED, user_id=user.id,
        ip_address=get_client_ip(request), target_type="customer", target_id=customer.id,
        detail={"consent_id": consent.id}, commit=False,
    )
    db.commit()
    db.refresh(customer)
    return _to_detail(customer)


@router.post("/{customer_id}/photos", response_model=CustomerDetail)
async def add_photos(
    request: Request,
    customer_id: str,
    files: list[UploadFile] = File(...),
    db: Session = Depends(get_db),
    user: User = Depends(require_staff),
) -> CustomerDetail:
    customer = db.get(Customer, customer_id)
    if customer is None or customer.is_deleted:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Customer not found")

    added = 0
    for f in files:
        data = await f.read()
        if not data:
            continue
        if len(data) > _MAX_PHOTO_BYTES:
            raise HTTPException(status.HTTP_413_REQUEST_ENTITY_TOO_LARGE, "Photo too large")
        try:
            add_photo_with_embedding(db, customer, data, source="upload")
            added += 1
        except NoFaceDetected as exc:
            raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, str(exc)) from exc

    audit.record(
        db, action=AuditAction.CUSTOMER_UPDATED, user_id=user.id,
        ip_address=get_client_ip(request), target_type="customer", target_id=customer.id,
        detail={"photos_added": added}, commit=False,
    )
    db.commit()
    engine.reload(db)
    db.refresh(customer)
    return _to_detail(customer)


@router.delete("/{customer_id}/photos/{photo_id}", response_model=CustomerDetail)
def delete_photo(
    request: Request,
    customer_id: str,
    photo_id: str,
    db: Session = Depends(get_db),
    user: User = Depends(require_staff),
) -> CustomerDetail:
    """Remove a single profile photo, its file, and the embedding derived from it."""
    customer = db.get(Customer, customer_id)
    if customer is None or customer.is_deleted:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Customer not found")
    photo = db.get(CustomerPhoto, photo_id)
    if photo is None or photo.customer_id != customer_id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Photo not found")

    # Delete the embedding(s) from this photo so its biometric data is gone too.
    db.execute(delete(FaceEmbedding).where(FaceEmbedding.photo_id == photo_id))
    storage.delete(photo.storage_path)
    db.delete(photo)

    audit.record(
        db, action=AuditAction.CUSTOMER_UPDATED, user_id=user.id,
        ip_address=get_client_ip(request), target_type="customer", target_id=customer.id,
        detail={"photo_removed": photo_id}, commit=False,
    )
    db.commit()
    engine.reload(db)  # gallery changed -> rebuild the recognition index
    db.refresh(customer)
    return _to_detail(customer)


@router.get("", response_model=list[CustomerSummary])
def list_customers(
    db: Session = Depends(get_db),
    user: User = Depends(require_staff),
    q: str | None = Query(default=None, description="name search"),
    limit: int = Query(default=50, le=200),
    offset: int = Query(default=0, ge=0),
) -> list[CustomerSummary]:
    stmt = select(Customer).where(Customer.is_deleted.is_(False))
    if q:
        stmt = stmt.where(Customer.full_name.ilike(f"%{q}%"))
    stmt = stmt.order_by(Customer.created_at.desc()).limit(limit).offset(offset)
    return [CustomerSummary.model_validate(c) for c in db.execute(stmt).scalars().all()]


@router.get("/{customer_id}", response_model=CustomerDetail)
def get_customer(
    customer_id: str,
    db: Session = Depends(get_db),
    user: User = Depends(require_staff),
) -> CustomerDetail:
    customer = db.get(Customer, customer_id)
    if customer is None or customer.is_deleted:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Customer not found")
    return _to_detail(customer)


@router.patch("/{customer_id}", response_model=CustomerDetail)
def update_customer(
    request: Request,
    customer_id: str,
    body: CustomerUpdate,
    db: Session = Depends(get_db),
    user: User = Depends(require_staff),
) -> CustomerDetail:
    customer = db.get(Customer, customer_id)
    if customer is None or customer.is_deleted:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Customer not found")

    if body.full_name is not None:
        customer.full_name = body.full_name
    if body.email is not None:
        customer.email_encrypted = encrypt_str(body.email) if body.email else None
    if body.phone is not None:
        customer.phone_encrypted = encrypt_str(body.phone) if body.phone else None
    if body.notes is not None:
        customer.notes_encrypted = encrypt_str(body.notes) if body.notes else None

    audit.record(
        db, action=AuditAction.CUSTOMER_UPDATED, user_id=user.id,
        ip_address=get_client_ip(request), target_type="customer", target_id=customer.id,
        detail={"fields": [k for k, v in body.model_dump().items() if v is not None]},
        commit=False,
    )
    db.commit()
    db.refresh(customer)
    return _to_detail(customer)


@router.delete("/{customer_id}")
def delete_customer(
    request: Request,
    customer_id: str,
    db: Session = Depends(get_db),
    user: User = Depends(require_admin),
) -> dict[str, str]:
    customer = db.get(Customer, customer_id)
    if customer is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Customer not found")

    for photo in customer.photos:
        storage.delete(photo.storage_path)

    audit.record(
        db, action=AuditAction.CUSTOMER_DELETED, user_id=user.id,
        ip_address=get_client_ip(request), target_type="customer", target_id=customer.id,
        detail={"full_name_redacted": True}, commit=False,
    )
    db.delete(customer)
    db.commit()
    engine.reload(db)
    return {"detail": "deleted"}
