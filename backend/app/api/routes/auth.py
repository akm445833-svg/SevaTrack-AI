"""Authentication, session and account endpoints."""
from __future__ import annotations

from dataclasses import dataclass

from fastapi import APIRouter, Depends, Request, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.database.session import get_db
from app.models import User
from app.schemas.auth import (
    EmailRequest,
    LogoutRequest,
    MessageResponse,
    PasswordChange,
    PasswordResetConfirm,
    RefreshRequest,
    TokenConfirm,
    TokenResponse,
    UserLogin,
    UserRead,
    UserRegister,
)
from app.services import audit_service, auth_service
from app.services import email_service

router = APIRouter(prefix="/auth", tags=["Authentication"])


@dataclass
class DeliveryReport:
    status: str = "not_requested"
    message: str | None = None
    retry_after_seconds: int | None = None

    @property
    def sent(self) -> bool:
        return self.status == "sent"


def _deliver_verification(
    db: Session, email: str, issued: auth_service.TokenIssueResult
) -> DeliveryReport:
    if issued.token is None:
        if issued.retry_after_seconds:
            return DeliveryReport(
                status="unavailable",
                message=(
                    "A verification email was sent recently. Please wait before "
                    "requesting another one."
                ),
                retry_after_seconds=issued.retry_after_seconds,
            )
        return DeliveryReport(
            status="not_requested",
            message=(
                "No verification email was sent. If the address belongs to an "
                "unverified account and the hourly limit has not been reached, "
                "request a new link."
            ),
        )
    if not email_service.is_configured():
        return DeliveryReport(
            status="unavailable",
            message=(
                "Email delivery is not configured on this server, so no message "
                "was sent."
            ),
        )
    try:
        email_service.send_verification_email(to=email, token=issued.token)
    except email_service.EmailDeliveryError:
        return DeliveryReport(
            status="failed",
            message=(
                "The verification email could not be sent. You can retry in a "
                "moment; the previous link was not delivered."
            ),
        )
    if not auth_service.record_delivery(
        db, email=email, purpose="email_verification"
    ):
        return DeliveryReport(
            status="failed",
            message=(
                "The verification email was accepted by the provider, but its "
                "one-time link could not be recorded. Request a new link."
            ),
        )
    return DeliveryReport(status="sent", message="Verification email sent.")


def _deliver_password_reset(
    db: Session, email: str, issued: auth_service.TokenIssueResult
) -> DeliveryReport:
    if issued.token is None:
        if issued.retry_after_seconds:
            return DeliveryReport(
                status="unavailable",
                message=(
                    "A password reset email was sent recently. Please wait before "
                    "requesting another one."
                ),
                retry_after_seconds=issued.retry_after_seconds,
            )
        return DeliveryReport(
            status="not_requested",
            message=(
                "No password reset email was sent. If an account exists and the "
                "hourly limit has not been reached, request a new link."
            ),
        )
    if not email_service.is_configured():
        return DeliveryReport(
            status="unavailable",
            message=(
                "Email delivery is not configured on this server, so no password "
                "reset message was sent. Contact the administrator."
            ),
        )
    try:
        email_service.send_password_reset_email(to=email, token=issued.token)
    except email_service.EmailDeliveryError:
        return DeliveryReport(
            status="failed",
            message=(
                "The password reset email could not be sent. You can retry in a "
                "moment; the previous link was not delivered."
            ),
        )
    if not auth_service.record_delivery(db, email=email, purpose="password_reset"):
        return DeliveryReport(
            status="failed",
            message=(
                "The password reset email was accepted by the provider, but its "
                "one-time link could not be recorded. Request a new link."
            ),
        )
    return DeliveryReport(status="sent", message="Password reset email sent.")


def _session_response(
    user: User,
    access: str | None,
    refresh: str | None,
    verification_token: str | None = None,
    delivery: DeliveryReport | None = None,
) -> TokenResponse:
    payload = auth_service.session_payload(user, access, refresh)
    report = delivery or DeliveryReport()
    return TokenResponse(
        **payload,
        email_verification_token=(
            auth_service.expose_token(verification_token)
            if not email_service.is_configured()
            else None
        ),
        verification_email_sent=report.sent,
        email_delivery=report.status,
        email_message=report.message,
        email_retry_after_seconds=report.retry_after_seconds,
    )


@router.post("/register", response_model=TokenResponse, status_code=status.HTTP_201_CREATED)
def register(
    payload: UserRegister,
    request: Request,
    db: Session = Depends(get_db),
) -> TokenResponse:
    user, access, refresh, verification = auth_service.register_user(
        db,
        name=payload.name,
        email=payload.email,
        password=payload.password,
        ip_address=audit_service.client_ip(request),
        user_agent=request.headers.get("user-agent"),
    )
    delivery = _deliver_verification(
        db, user.email, auth_service.TokenIssueResult(token=verification)
    )
    return _session_response(user, access, refresh, verification, delivery)


@router.post("/login", response_model=TokenResponse)
def login(
    payload: UserLogin,
    request: Request,
    db: Session = Depends(get_db),
) -> TokenResponse:
    user, access, refresh = auth_service.authenticate(
        db,
        email=payload.email,
        password=payload.password,
        ip_address=audit_service.client_ip(request),
        user_agent=request.headers.get("user-agent"),
    )
    return _session_response(user, access, refresh)


@router.post("/refresh", response_model=TokenResponse)
def refresh(
    payload: RefreshRequest,
    request: Request,
    db: Session = Depends(get_db),
) -> TokenResponse:
    access, new_refresh, user = auth_service.refresh_session(
        db,
        refresh_token=payload.refresh_token,
        ip_address=audit_service.client_ip(request),
        user_agent=request.headers.get("user-agent"),
    )
    return _session_response(user, access, new_refresh)


@router.post("/logout", response_model=MessageResponse)
def logout(
    payload: LogoutRequest,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> MessageResponse:
    auth_service.logout(
        db,
        user=current_user,
        refresh_token=payload.refresh_token,
        ip_address=audit_service.client_ip(request),
    )
    return MessageResponse(message="Signed out on all sessions for this account")


@router.post("/verify-email/request", response_model=MessageResponse)
def request_email_verification(
    payload: EmailRequest,
    request: Request,
    db: Session = Depends(get_db),
) -> MessageResponse:
    issued = auth_service.request_email_verification(
        db, email=payload.email, ip_address=audit_service.client_ip(request)
    )
    delivery = _deliver_verification(db, payload.email, issued)
    return MessageResponse(
        message=(
            "If that address belongs to an unverified account, a verification link "
            "has been generated."
        ),
        token=(
            auth_service.expose_token(issued.token)
            if not email_service.is_configured()
            else None
        ),
        email_sent=delivery.sent,
        email_delivery=delivery.status,
        email_message=delivery.message,
        email_retry_after_seconds=delivery.retry_after_seconds,
    )


@router.post("/verify-email/confirm", response_model=MessageResponse)
def confirm_email_verification(
    payload: TokenConfirm,
    request: Request,
    db: Session = Depends(get_db),
) -> MessageResponse:
    auth_service.confirm_email_verification(
        db, token=payload.token, ip_address=audit_service.client_ip(request)
    )
    return MessageResponse(message="Email address verified")


@router.post("/password-reset/request", response_model=MessageResponse)
def request_password_reset(
    payload: EmailRequest,
    request: Request,
    db: Session = Depends(get_db),
) -> MessageResponse:
    issued = auth_service.request_password_reset(
        db, email=payload.email, ip_address=audit_service.client_ip(request)
    )
    delivery = _deliver_password_reset(db, payload.email, issued)
    return MessageResponse(
        message=(
            "If an account exists for that address, a password reset link has been "
            "generated."
        ),
        token=(
            auth_service.expose_token(issued.token)
            if not email_service.is_configured()
            else None
        ),
        email_sent=delivery.sent,
        email_delivery=delivery.status,
        email_message=delivery.message,
        email_retry_after_seconds=delivery.retry_after_seconds,
    )


@router.post("/password-reset/confirm", response_model=MessageResponse)
def confirm_password_reset(
    payload: PasswordResetConfirm,
    request: Request,
    db: Session = Depends(get_db),
) -> MessageResponse:
    auth_service.confirm_password_reset(
        db,
        token=payload.token,
        new_password=payload.new_password,
        ip_address=audit_service.client_ip(request),
    )
    return MessageResponse(
        message="Password updated. Sign in with your new password."
    )


@router.post("/change-password", response_model=TokenResponse)
def change_password(
    payload: PasswordChange,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> TokenResponse:
    access, refresh = auth_service.change_password(
        db,
        user=current_user,
        current_password=payload.current_password,
        new_password=payload.new_password,
        ip_address=audit_service.client_ip(request),
        user_agent=request.headers.get("user-agent"),
    )
    db.refresh(current_user)
    return _session_response(current_user, access, refresh)


@router.get("/me", response_model=UserRead)
def me(current_user: User = Depends(get_current_user)) -> UserRead:
    return UserRead(**auth_service.serialize_user(current_user))
