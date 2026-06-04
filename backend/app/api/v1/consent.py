"""Consent capture, withdrawal, and re-grant.

Consent is recorded BEFORE a customer profile exists (the workflow is: detect -> request
consent -> opt-in + signature -> only then create profile). The returned consent id is
passed to ``POST /customers`` to bind it to the new profile. After a withdrawal, consent
can be re-granted with a fresh signature, which returns the customer to recognition.
"""

from __future__ import annotations

from datetime import UTC, datetime

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy.orm import Session

from app.api.deps import get_client_ip, get_user_agent, require_staff
from app.core.encryption import encrypt_str
from app.db.session import get_db
from app.models.consent import ConsentRecord
from app.models.customer import ConsentStatus, Customer
from app.models.user import User
from app.recognition.engine import engine
from app.schemas.consent import ConsentCreate, ConsentOut, ConsentWithdraw
from app.services import audit
from app.services.audit import AuditAction

router = APIRouter()


@router.post("", response_model=ConsentOut, status_code=status.HTTP_201_CREATED)
def create_consent(
    request: Request,
    body: ConsentCreate,
    db: Session = Depends(get_db),
    user: User = Depends(require_staff),
    user_agent: str | None = Depends(get_user_agent),
) -> ConsentOut:
    """Capture a digitally-signed opt-in. Not yet linked to a customer."""
    record = ConsentRecord(
        customer_id=None,
        signature_encrypted=encrypt_str(body.signature),
        consented_at=datetime.now(UTC),
        staff_user_id=user.id,
        consent_text_version=body.consent_text_version,
    )
    db.add(record)
    db.flush()
    audit.record(
        db, action=AuditAction.CONSENT_COLLECTED, user_id=user.id,
        ip_address=get_client_ip(request), user_agent=user_agent,
        target_type="consent", target_id=record.id, commit=False,
    )
    db.commit()
    db.refresh(record)
    return ConsentOut.model_validate(record)


@router.post("/{customer_id}/withdraw", response_model=ConsentOut)
def withdraw_consent(
    request: Request,
    customer_id: str,
    body: ConsentWithdraw,
    db: Session = Depends(get_db),
    user: User = Depends(require_staff),
) -> ConsentOut:
    """Withdraw consent for a customer: marks consent withdrawn, flips the customer to
    WITHDRAWN (removing them from recognition), and rebuilds the index. Full erasure is
    a separate admin action (``DELETE /customers/{id}``)."""
    customer = db.get(Customer, customer_id)
    if customer is None or customer.is_deleted:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Customer not found")

    active = [c for c in customer.consents if c.is_active]
    if not active:
        raise HTTPException(status.HTTP_409_CONFLICT, "No active consent to withdraw")
    latest = max(active, key=lambda c: c.consented_at)
    latest.withdrawn_at = datetime.now(UTC)
    latest.withdrawn_by_user_id = user.id
    customer.consent_status = ConsentStatus.WITHDRAWN.value

    audit.record(
        db, action=AuditAction.CONSENT_WITHDRAWN, user_id=user.id,
        ip_address=get_client_ip(request), target_type="customer", target_id=customer.id,
        note=body.reason, commit=False,
    )
    db.commit()
    engine.reload(db)  # consenting set changed -> drop from index
    db.refresh(latest)
    return ConsentOut.model_validate(latest)


@router.post("/{customer_id}/regrant", response_model=ConsentOut, status_code=status.HTTP_201_CREATED)
def regrant_consent(
    request: Request,
    customer_id: str,
    body: ConsentCreate,
    db: Session = Depends(get_db),
    user: User = Depends(require_staff),
    user_agent: str | None = Depends(get_user_agent),
) -> ConsentOut:
    """Re-grant consent after a withdrawal: capture a fresh signed opt-in bound to the
    existing customer, flip them back to ACTIVE, and return them to recognition."""
    customer = db.get(Customer, customer_id)
    if customer is None or customer.is_deleted:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Customer not found")
    if customer.consent_status == ConsentStatus.ACTIVE.value:
        raise HTTPException(status.HTTP_409_CONFLICT, "Consent is already active")

    record = ConsentRecord(
        customer_id=customer.id,
        signature_encrypted=encrypt_str(body.signature),
        consented_at=datetime.now(UTC),
        staff_user_id=user.id,
        consent_text_version=body.consent_text_version,
    )
    db.add(record)
    db.flush()
    customer.consent_status = ConsentStatus.ACTIVE.value

    audit.record(
        db, action=AuditAction.CONSENT_COLLECTED, user_id=user.id,
        ip_address=get_client_ip(request), user_agent=user_agent,
        target_type="customer", target_id=customer.id,
        detail={"regrant": True, "consent_id": record.id}, commit=False,
    )
    db.commit()
    engine.reload(db)  # consenting set changed -> re-enter index
    db.refresh(record)
    return ConsentOut.model_validate(record)
