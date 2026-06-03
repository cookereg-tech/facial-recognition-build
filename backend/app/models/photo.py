from __future__ import annotations

from typing import TYPE_CHECKING

from sqlalchemy import ForeignKey, Integer, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, TimestampMixin, UUIDPrimaryKeyMixin

if TYPE_CHECKING:
    from app.models.customer import Customer


class CustomerPhoto(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """A stored profile photo. The image bytes live on disk/object storage; we keep a
    path and metadata here. Photos are used to generate embeddings and for display."""

    __tablename__ = "customer_photos"

    customer_id: Mapped[str] = mapped_column(
        ForeignKey("customers.id", ondelete="CASCADE"), index=True, nullable=False
    )
    storage_path: Mapped[str] = mapped_column(String(512), nullable=False)
    content_type: Mapped[str] = mapped_column(String(64), default="image/jpeg")
    width: Mapped[int] = mapped_column(Integer, default=0)
    height: Mapped[int] = mapped_column(Integer, default=0)
    source: Mapped[str] = mapped_column(String(32), default="upload")  # upload|capture

    customer: Mapped[Customer] = relationship(back_populates="photos")
