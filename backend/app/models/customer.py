from __future__ import annotations

import enum
from typing import TYPE_CHECKING

from sqlalchemy import Boolean, LargeBinary, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, TimestampMixin, UUIDPrimaryKeyMixin

if TYPE_CHECKING:
    from app.models.consent import ConsentRecord
    from app.models.embedding import FaceEmbedding
    from app.models.photo import CustomerPhoto


class ConsentStatus(str, enum.Enum):
    ACTIVE = "active"
    WITHDRAWN = "withdrawn"


class Customer(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "customers"

    # Required fields
    full_name: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    consent_status: Mapped[str] = mapped_column(
        String(16), default=ConsentStatus.ACTIVE.value, nullable=False, index=True
    )

    # Optional fields — encrypted at rest, NEVER surfaced in recognition UI and only
    # readable by staff/admin via the profile endpoint.
    email_encrypted: Mapped[bytes | None] = mapped_column(LargeBinary, nullable=True)
    phone_encrypted: Mapped[bytes | None] = mapped_column(LargeBinary, nullable=True)
    notes_encrypted: Mapped[bytes | None] = mapped_column(LargeBinary, nullable=True)

    # Soft-deletion marker; hard deletion is performed by the deletion workflow.
    is_deleted: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False, index=True)

    photos: Mapped[list[CustomerPhoto]] = relationship(
        back_populates="customer", cascade="all, delete-orphan"
    )
    embeddings: Mapped[list[FaceEmbedding]] = relationship(
        back_populates="customer", cascade="all, delete-orphan"
    )
    consents: Mapped[list[ConsentRecord]] = relationship(
        back_populates="customer", cascade="all, delete-orphan"
    )
