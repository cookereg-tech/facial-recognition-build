from __future__ import annotations

from sqlalchemy import Boolean, Float, ForeignKey, Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, TimestampMixin, UUIDPrimaryKeyMixin


class DetectionEvent(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """A single recognition result from the camera worker.

    We store the *outcome* (matched customer, score, tier) and a small face thumbnail
    path for the dashboard — never the raw embedding of the detected face.
    """

    __tablename__ = "detection_events"

    camera_id: Mapped[str] = mapped_column(String(32), default="cam0", index=True)
    matched_customer_id: Mapped[str | None] = mapped_column(
        ForeignKey("customers.id", ondelete="SET NULL"), nullable=True, index=True
    )
    score: Mapped[float] = mapped_column(Float, default=0.0)  # cosine similarity 0..1
    confidence_pct: Mapped[int] = mapped_column(Integer, default=0)
    status: Mapped[str] = mapped_column(String(24), default="unknown", index=True)
    # likely | possible | low_confidence | unknown
    thumbnail_path: Mapped[str | None] = mapped_column(String(512), nullable=True)

    # Staff decision support outcome
    confirmed: Mapped[bool] = mapped_column(Boolean, default=False, index=True)
    confirmed_customer_id: Mapped[str | None] = mapped_column(
        ForeignKey("customers.id", ondelete="SET NULL"), nullable=True
    )
    confirmed_by_user_id: Mapped[str | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
