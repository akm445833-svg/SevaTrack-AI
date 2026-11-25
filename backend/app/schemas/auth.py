"""Authentication and account-management schemas."""
from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator

from app.core.security import password_policy_errors

EmailDeliveryStatus = Literal["sent", "unavailable", "failed", "not_requested"]


def _validate_password(value: str) -> str:
    errors = password_policy_errors(value)
    if errors:
        raise ValueError("; ".join(errors))
    return value


class UserRegister(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    email: EmailStr
    password: str = Field(min_length=1, max_length=128)

    @field_validator("password")
    @classmethod
    def validate_password(cls, value: str) -> str:
        return _validate_password(value)


class UserLogin(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=128)


class UserRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    email: str
    role: str
    created_at: datetime
    email_verified: bool = False
    email_verified_at: datetime | None = None
    is_locked: bool = False
    is_disabled: bool = False
    last_login_at: datetime | None = None
    failed_login_attempts: int = 0


class TokenResponse(BaseModel):
    # Absent when registration succeeds but the email must be verified first.
    access_token: str | None = None
    refresh_token: str | None = None
    token_type: str = "bearer"
    expires_in: int | None = None
    user: UserRead
    # Development only: returned because no email provider is configured yet.
    email_verification_token: str | None = None
    # Truthful delivery state. False means no provider accepted the message.
    verification_email_sent: bool = False
    email_delivery: EmailDeliveryStatus = "not_requested"
    email_message: str | None = None
    email_retry_after_seconds: int | None = None


class RefreshRequest(BaseModel):
    refresh_token: str = Field(min_length=8, max_length=256)


class LogoutRequest(BaseModel):
    refresh_token: str | None = Field(default=None, max_length=256)


class MessageResponse(BaseModel):
    message: str
    # Development only, when a one-time token would otherwise be emailed.
    token: str | None = None
    # Truthful delivery state; never set to True without a provider accepting it.
    email_sent: bool = False
    email_delivery: EmailDeliveryStatus = "not_requested"
    email_message: str | None = None
    email_retry_after_seconds: int | None = None


class EmailRequest(BaseModel):
    email: EmailStr


class TokenConfirm(BaseModel):
    token: str = Field(min_length=8, max_length=256)

class PasswordResetConfirm(BaseModel):
    token: str = Field(min_length=8, max_length=256)
    new_password: str = Field(min_length=1, max_length=128)

    @field_validator("new_password")
    @classmethod
    def validate_password(cls, value: str) -> str:
        return _validate_password(value)


class PasswordChange(BaseModel):
    current_password: str = Field(min_length=1, max_length=128)
    new_password: str = Field(min_length=1, max_length=128)

    @field_validator("new_password")
    @classmethod
    def validate_password(cls, value: str) -> str:
        return _validate_password(value)


class UserUpdateRequest(BaseModel):
    role: str | None = Field(default=None, pattern="^(citizen|admin)$")
    is_locked: bool | None = None


class UserListResponse(BaseModel):
    items: list[UserRead]
    total: int
    page: int
    page_size: int
    pages: int


class AuditLogRead(BaseModel):
    id: int
    actor_id: int | None
    actor_email: str | None
    actor_role: str | None
    action: str
    target_type: str | None
    target_id: str | None
    detail: str | None
    ip_address: str | None
    created_at: datetime


class AuditLogListResponse(BaseModel):
    items: list[AuditLogRead]
    total: int
    page: int
    page_size: int
    pages: int
