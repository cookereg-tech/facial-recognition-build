from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, ConfigDict, EmailStr, Field


class PhotoOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    storage_path: str
    source: str
    created_at: datetime


class CustomerCreate(BaseModel):
    """Customer creation payload. Requires a consent record id proving opt-in was
    captured first (enforced by the endpoint)."""

    full_name: str = Field(min_length=1, max_length=255)
    consent_id: str
    # Optional fields — stored encrypted, never shown in recognition UI.
    email: EmailStr | None = None
    phone: str | None = Field(default=None, max_length=32)
    notes: str | None = Field(default=None, max_length=2000)


class CustomerUpdate(BaseModel):
    full_name: str | None = Field(default=None, min_length=1, max_length=255)
    email: EmailStr | None = None
    phone: str | None = Field(default=None, max_length=32)
    notes: str | None = Field(default=None, max_length=2000)


class CustomerSummary(BaseModel):
    """Safe projection for lists and recognition UI. NO optional/sensitive fields,
    NO embeddings."""

    model_config = ConfigDict(from_attributes=True)
    id: str
    full_name: str
    consent_status: str
    created_at: datetime
    photos: list[PhotoOut] = []


class CustomerDetail(CustomerSummary):
    """Full profile view. Optional fields are populated only for authorised roles and
    are decrypted on the fly — embeddings are never included."""

    email: str | None = None
    phone: str | None = None
    notes: str | None = None
