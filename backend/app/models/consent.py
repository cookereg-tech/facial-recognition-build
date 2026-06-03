from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import DateTime, ForeignKey, LargeBinary, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, TimestampMixin, UUIDPrimaryKeyMixin

if TYPE_CHECKING:
    from app.models.customer import Customer


class ConsentRecord(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Immutable record of an opt-in (and any later withdrawal).

    The digital signature image (data URL / PNG bytes) is encrypted at rest. A customer
    may have multiple records over time; the latest non-withdrawn one is authoritative.
    """

    __tablename__ = "consent_records"

    # Nullable: consent is captured at opt-in, BEFORE the customer profile is created.
    # The customer is linked when the profile is created against this consent id.
    customer_id: Mapped[str | None] = mapped_column(
        ForeignKey("customers.id", ondelete="CASCADE"), index=True, nullable=True
    )
    signature_encrypted: Mapped[bytes] = mapped_column(LargeBinary, nullable=False)
    consented_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    staff_user_id: Mapped[str] = mapped_column(ForeignKey("users.id"), nullable=False)
    consent_text_version: Mapped[str] = mapped_column(String(32), default="v1")

    withdrawn_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    withdrawn_by_user_id: Mapped[str | None] = mapped_column(ForeignKey("users.id"), nullable=True)

    customer: Mapped[Customer] = relationship(back_populates="consents")

    @property
    def is_active(self) -> bool:
        return self.withdrawn_at is None
