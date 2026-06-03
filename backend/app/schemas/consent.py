from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class ConsentCreate(BaseModel):
    """Captured at the point of opt-in, BEFORE a customer profile exists.

    ``signature`` is a base64 data URL (e.g. a signature-pad PNG). It is encrypted at
    rest and never returned by the API.
    """

    signature: str = Field(min_length=1, description="base64 data URL of the signature")
    consent_text_version: str = "v1"


class ConsentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    customer_id: str | None = None
    consented_at: datetime
    staff_user_id: str
    consent_text_version: str
    withdrawn_at: datetime | None = None
    is_active: bool


class ConsentWithdraw(BaseModel):
    reason: str | None = Field(default=None, max_length=500)
