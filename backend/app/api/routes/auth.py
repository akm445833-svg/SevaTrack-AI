"""Authentication, session and account endpoints."""
from __future__ import annotations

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

router = APIRouter(prefix="/auth", tags=["Authentication"])


def _session_response(
    user: User, access: str, refresh: str, verification_token: str | None = None
) -> TokenResponse:
    payload = auth_service.session_payload(user, access, refresh)
    return TokenResponse(
        **payload,
        email_verification_token=auth_service.expose_token(verification_token),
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
    return _session_response(user, access, refresh, verification)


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
    token = auth_service.request_email_verification(
        db, email=payload.email, ip_address=audit_service.client_ip(request)
    )
    return MessageResponse(
        message=(
            "If that address belongs to an unverified account, a verification link "
            "has been generated."
        ),
        token=auth_service.expose_token(token),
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
    token = auth_service.request_password_reset(
        db, email=payload.email, ip_address=audit_service.client_ip(request)
    )
    return MessageResponse(
        message="If an account exists for that address, a password reset link has been generated.",
        token=auth_service.expose_token(token),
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
