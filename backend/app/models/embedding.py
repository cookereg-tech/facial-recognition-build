from __future__ import annotations

from typing import TYPE_CHECKING

from sqlalchemy import ForeignKey, Integer, LargeBinary, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, TimestampMixin, UUIDPrimaryKeyMixin

if TYPE_CHECKING:
    from app.models.customer import Customer


class FaceEmbedding(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """An encrypted ArcFace embedding.

    The raw vector is AES-256-GCM encrypted (``vector_encrypted``) with the customer id
    bound in as AAD. The plaintext vector is only ever materialised inside the
    recognition engine when (re)building the in-memory FAISS index — never serialised
    to an API response or a log.
    """

    __tablename__ = "face_embeddings"

    customer_id: Mapped[str] = mapped_column(
        ForeignKey("customers.id", ondelete="CASCADE"), index=True, nullable=False
    )
    photo_id: Mapped[str | None] = mapped_column(
        ForeignKey("customer_photos.id", ondelete="SET NULL"), nullable=True
    )
    vector_encrypted: Mapped[bytes] = mapped_column(LargeBinary, nullable=False)
    dim: Mapped[int] = mapped_column(Integer, default=512, nullable=False)
    model: Mapped[str] = mapped_column(String(64), default="arcface")

    customer: Mapped[Customer] = relationship(back_populates="embeddings")
