from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class UserCreate(BaseModel):
    # Login identifier - may be a username or an email address.
    email: str = Field(min_length=1, max_length=255)
    full_name: str = Field(default="", max_length=255)
    password: str = Field(min_length=10, max_length=256)
    role: str = Field(default="staff", pattern="^(staff|admin)$")


class UserUpdate(BaseModel):
    email: str | None = Field(default=None, min_length=1, max_length=255)
    full_name: str | None = Field(default=None, max_length=255)
    role: str | None = Field(default=None, pattern="^(staff|admin)$")
    is_active: bool | None = None
    password: str | None = Field(default=None, min_length=10, max_length=256)


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    email: str
    full_name: str
    role: str
    is_active: bool
    created_at: datetime


class AuditLogOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    user_id: str | None
    action: str
    target_type: str | None
    target_id: str | None
    ip_address: str | None
    detail: dict | None
    created_at: datetime


class SettingUpdate(BaseModel):
    value: dict


class SettingOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    key: str
    value: dict
