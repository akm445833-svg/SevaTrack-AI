"""Shared FastAPI dependencies (authentication and role checks)."""
from __future__ import annotations

import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.security import decode_access_token
from app.database.session import get_db
from app.models import User

bearer_scheme = HTTPBearer(auto_error=False)


def _unauthorised(detail: str) -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail=detail,
        headers={"WWW-Authenticate": "Bearer"},
    )


def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    db: Session = Depends(get_db),
) -> User:
    if credentials is None or not credentials.credentials:
        raise _unauthorised("Authentication required")
    try:
        payload = decode_access_token(credentials.credentials)
    except jwt.ExpiredSignatureError as exc:
        raise _unauthorised("Session expired, please sign in again") from exc
    except jwt.PyJWTError as exc:
        raise _unauthorised("Invalid authentication token") from exc

    subject = payload.get("sub")
    if subject is None:
        raise _unauthorised("Invalid authentication token")
    try:
        user_id = int(subject)
    except (TypeError, ValueError) as exc:
        raise _unauthorised("Invalid authentication token") from exc

    user = db.get(User, user_id)
    if user is None:
        raise _unauthorised("User account no longer exists")
    try:
        token_version = int(payload.get("ver", 0))
    except (TypeError, ValueError) as exc:
        raise _unauthorised("Invalid authentication token") from exc
    if token_version != user.token_version:
        raise _unauthorised("Session has been revoked, please sign in again")
    if settings.require_email_verification and user.email_verified_at is None:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Verify your email address before continuing",
        )
    return user


def require_admin(user: User = Depends(get_current_user)) -> User:
    if user.role != "admin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Administrator role required for this action",
        )
    return user
