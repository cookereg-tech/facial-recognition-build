from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, ConfigDict


class DetectionOut(BaseModel):
    """A recognition result for the dashboard. Carries the *suggestion* only — never an
    embedding. ``customer`` is included for non-unknown results to render the card."""

    model_config = ConfigDict(from_attributes=True)
    id: str
    camera_id: str
    status: str            # likely | possible | low_confidence | unknown
    score: float
    confidence_pct: int
    matched_customer_id: str | None = None
    matched_customer_name: str | None = None
    matched_customer_photo: str | None = None
    thumbnail_path: str | None = None
    confirmed: bool = False
    created_at: datetime


class ConfirmMatchRequest(BaseModel):
    """Staff decision-support action. ``customer_id`` allows confirming the suggested
    match OR overriding to a different existing customer."""

    customer_id: str


class IdentifyResult(BaseModel):
    """Result of a single on-demand capture (e.g. a consenting check-in)."""

    status: str
    score: float
    confidence_pct: int
    matched_customer_id: str | None = None
    matched_customer_name: str | None = None
    detection_id: str | None = None
    warning: str | None = None
