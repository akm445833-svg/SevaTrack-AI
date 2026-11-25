"""Authentication, session lifecycle and administrator user management."""
from __future__ import annotations

from datetime import timedelta
from dataclasses import dataclass
import math
import uuid

from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.security import (
    access_token_expires_in,
    create_access_token,
    dummy_password_check,
    generate_opaque_token,
    hash_password,
    hash_token,
    password_policy_errors,
    verify_password,
)
from app.models import AuthToken, LoginAttempt, RefreshToken, User
from app.services import audit_service
from app.utils.dates import utcnow


class AuthError(Exception):
    def __init__(
        self,
        status_code: int,
        detail: str,
        *,
        headers: dict[str, str] | None = None,
    ) -> None:
        super().__init__(detail)
        self.status_code = status_code
        self.detail = detail
        self.headers = headers


@dataclass
class TokenIssueResult:
    """Outcome of a one-time email token request.

    ``token`` is present only when a new token was issued. ``retry_after`` is set
    when a per-address cooldown blocked the request; it is never set for an
    unknown address, so callers cannot use it to enumerate accounts.
    """

    token: str | None = None
    retry_after_seconds: int | None = None


def _cooldown_remaining(
    db: Session, user: User, purpose: str, cooldown_seconds: int
) -> int:
    if cooldown_seconds <= 0:
        return 0
    latest = (
        db.query(AuthToken)
        .filter(
            AuthToken.user_id == user.id,
            AuthToken.purpose == purpose,
            AuthToken.delivered_at.isnot(None),
        )
        .order_by(AuthToken.delivered_at.desc())
        .first()
    )
    if latest is None or latest.delivered_at is None:
        return 0
    elapsed = (utcnow() - latest.delivered_at).total_seconds()
    return max(0, math.ceil(cooldown_seconds - elapsed))


def record_delivery(db: Session, *, email: str, purpose: str) -> bool:
    """Mark the newest unused token for an address as accepted by the provider.

    Called only after a successful send. Returns False when there is no matching
    token, so callers can report the truth instead of assuming success.
    """
    user = db.query(User).filter(User.email == email.strip().lower()).first()
    if user is None:
        return False
    row = (
        db.query(AuthToken)
        .filter(
            AuthToken.user_id == user.id,
            AuthToken.purpose == purpose,
            AuthToken.used_at.is_(None),
        )
        .order_by(AuthToken.created_at.desc())
        .first()
    )
    if row is None:
        return False
    row.delivered_at = utcnow()
    db.commit()
    return True



def serialize_user(user: User) -> dict:
    now = utcnow()
    return {
        "id": user.id,
        "name": user.name,
        "email": user.email,
        "role": user.role,
        "created_at": user.created_at,
        "email_verified": user.email_verified_at is not None,
        "email_verified_at": user.email_verified_at,
        "is_locked": bool(user.locked_until and user.locked_until > now),
        "is_disabled": user.disabled_at is not None,
        "last_login_at": user.last_login_at,
        "failed_login_attempts": user.failed_login_attempts,
    }


def _new_refresh_token(
    user: User,
    *,
    family_id: str,
    ip_address: str | None,
    user_agent: str | None,
) -> tuple[RefreshToken, str]:
    plain = generate_opaque_token("rt_")
    now = utcnow()
    row = RefreshToken(
        user_id=user.id,
        family_id=family_id,
        token_hash=hash_token(plain),
        expires_at=now + timedelta(days=settings.refresh_token_expire_days),
        user_agent=(user_agent or "")[:200] or None,
        ip_address=(ip_address or "")[:64] or None,
        created_at=now,
    )
    return row, plain


def issue_session(
    db: Session,
    user: User,
    *,
    ip_address: str | None = None,
    user_agent: str | None = None,
) -> tuple[str, str]:
    """Create an access/refresh pair. Caller commits."""
    family_id = uuid.uuid4().hex
    row, plain = _new_refresh_token(
        user, family_id=family_id, ip_address=ip_address, user_agent=user_agent
    )
    db.add(row)
    access = create_access_token(str(user.id), user.role, version=user.token_version)
    return access, plain


def register_user(
    db: Session,
    *,
    name: str,
    email: str,
    password: str,
    ip_address: str | None = None,
    user_agent: str | None = None,
) -> tuple[User, str | None, str | None, str | None]:
    errors = password_policy_errors(password)
    if errors:
        raise AuthError(422, "; ".join(errors))
    normalized = email.strip().lower()
    if db.query(User.id).filter(User.email == normalized).first() is not None:
        raise AuthError(409, "An account with this email already exists")
    user = User(
        name=name.strip(),
        email=normalized,
        hashed_password=hash_password(password),
        role="citizen",
    )
    db.add(user)
    db.flush()
    audit_service.record(
        db,
        "register",
        actor=user,
        target_type="user",
        target_id=user.id,
        ip_address=ip_address,
    )
    verification_plain, _ = _issue_one_time_token(db, user, "email_verification")
    if settings.require_email_verification:
        access, refresh = None, None
    else:
        access, refresh = issue_session(
            db, user, ip_address=ip_address, user_agent=user_agent
        )
    db.commit()
    db.refresh(user)
    return user, access, refresh, verification_plain


def authenticate(
    db: Session,
    *,
    email: str,
    password: str,
    ip_address: str | None = None,
    user_agent: str | None = None,
) -> tuple[User, str, str]:
    normalized = email.strip().lower()
    now = utcnow()
    user = db.query(User).filter(User.email == normalized).first()

    if user is not None and user.disabled_at is not None:
        audit_service.record(
            db,
            "login_locked",
            actor=user,
            detail="Disabled account attempted to sign in",
            ip_address=ip_address,
        )
        db.commit()
        raise AuthError(403, "This account has been disabled by an administrator")

    if user is not None and user.locked_until and user.locked_until > now:
        retry_after = max(1, int(math.ceil((user.locked_until - now).total_seconds())))
        audit_service.record(
            db,
            "login_locked",
            actor=user,
            detail="Login attempted while the account is locked",
            ip_address=ip_address,
        )
        db.commit()
        raise AuthError(
            429,
            "Too many failed sign-in attempts. Try again later or reset your password.",
            headers={"Retry-After": str(retry_after)},
        )

    if user is not None and user.locked_until and user.locked_until <= now:
        user.locked_until = None
        user.failed_login_attempts = 0

    password_ok = False
    if user is None:
        dummy_password_check(password)
    else:
        password_ok = verify_password(password, user.hashed_password)

    if not password_ok or user is None:
        _record_failed_login(db, user, normalized, ip_address)
        raise AuthError(401, "Invalid email or password")

    if settings.require_email_verification and user.email_verified_at is None:
        db.add(
            LoginAttempt(
                email=normalized,
                user_id=user.id,
                success=False,
                ip_address=ip_address,
            )
        )
        audit_service.record(
            db,
            "login_failed",
            actor=user,
            detail="Email address has not been verified",
            ip_address=ip_address,
        )
        db.commit()
        raise AuthError(403, "Verify your email address before signing in")

    user.failed_login_attempts = 0
    user.locked_until = None
    user.last_login_at = now
    db.add(
        LoginAttempt(
            email=normalized, user_id=user.id, success=True, ip_address=ip_address
        )
    )
    audit_service.record(
        db,
        "login_success",
        actor=user,
        target_type="user",
        target_id=user.id,
        ip_address=ip_address,
    )
    access, refresh = issue_session(
        db, user, ip_address=ip_address, user_agent=user_agent
    )
    db.commit()
    db.refresh(user)
    return user, access, refresh


def _record_failed_login(
    db: Session, user: User | None, email: str, ip_address: str | None
) -> None:
    now = utcnow()
    window_start = now - timedelta(minutes=settings.login_window_minutes)
    previous = (
        db.query(LoginAttempt)
        .filter(
            LoginAttempt.email == email,
            LoginAttempt.success.is_(False),
            LoginAttempt.created_at >= window_start,
        )
        .count()
    )
    db.add(
        LoginAttempt(
            email=email,
            user_id=user.id if user is not None else None,
            success=False,
            ip_address=ip_address,
        )
    )
    attempts = previous + 1
    locked = False
    if user is not None:
        user.failed_login_attempts = attempts
        if attempts >= settings.login_max_attempts:
            user.locked_until = now + timedelta(minutes=settings.login_lockout_minutes)
            locked = True
    audit_service.record(
        db,
        "login_locked" if locked else "login_failed",
        actor=user,
        actor_email=email,
        detail=(
            f"Account locked after {attempts} failed attempts"
            if locked
            else f"Failed sign-in attempt {attempts}"
        ),
        ip_address=ip_address,
    )
    db.commit()


def refresh_session(
    db: Session,
    *,
    refresh_token: str,
    ip_address: str | None = None,
    user_agent: str | None = None,
) -> tuple[str, str, User]:
    now = utcnow()
    token_hash = hash_token((refresh_token or "").strip())
    row = db.query(RefreshToken).filter(RefreshToken.token_hash == token_hash).first()
    if row is None:
        raise AuthError(401, "Invalid refresh token")

    if row.revoked_at is not None:
        # A rotated token was presented again: assume theft and revoke the family.
        db.query(RefreshToken).filter(
            RefreshToken.family_id == row.family_id, RefreshToken.revoked_at.is_(None)
        ).update({RefreshToken.revoked_at: now}, synchronize_session=False)
        audit_service.record(
            db,
            "refresh_reuse_detected",
            actor_email=row.user.email if row.user else None,
            target_type="user",
            target_id=row.user_id,
            detail="Revoked refresh token was reused; token family revoked",
            ip_address=ip_address,
        )
        db.commit()
        raise AuthError(401, "Refresh token has been revoked, please sign in again")

    if row.expires_at <= now:
        row.revoked_at = now
        db.commit()
        raise AuthError(401, "Refresh token has expired, please sign in again")

    user = db.get(User, row.user_id)
    if user is None:
        raise AuthError(401, "The account no longer exists")
    if user.disabled_at is not None:
        raise AuthError(403, "This account has been disabled by an administrator")
    if settings.require_email_verification and user.email_verified_at is None:
        raise AuthError(403, "Verify your email address before continuing")
    if user.locked_until and user.locked_until > now:
        raise AuthError(429, "Account is temporarily locked, please try again later")

    new_row, plain = _new_refresh_token(
        user,
        family_id=row.family_id,
        ip_address=ip_address,
        user_agent=user_agent,
    )
    db.add(new_row)
    db.flush()
    row.revoked_at = now
    row.replaced_by_id = new_row.id
    access = create_access_token(str(user.id), user.role, version=user.token_version)
    audit_service.record(
        db,
        "token_refreshed",
        actor=user,
        target_type="user",
        target_id=user.id,
        ip_address=ip_address,
    )
    db.commit()
    return access, plain, user


def logout(
    db: Session,
    *,
    user: User,
    refresh_token: str | None = None,
    ip_address: str | None = None,
) -> None:
    now = utcnow()
    query = db.query(RefreshToken).filter(
        RefreshToken.user_id == user.id, RefreshToken.revoked_at.is_(None)
    )
    if refresh_token:
        query = query.filter(RefreshToken.token_hash == hash_token(refresh_token.strip()))
    query.update({RefreshToken.revoked_at: now}, synchronize_session=False)
    user.token_version += 1
    audit_service.record(
        db,
        "logout",
        actor=user,
        target_type="user",
        target_id=user.id,
        ip_address=ip_address,
    )
    db.commit()


def _issue_one_time_token(
    db: Session, user: User, purpose: str
) -> tuple[str, AuthToken]:
    now = utcnow()
    if purpose == "email_verification":
        expires = now + timedelta(hours=settings.email_verification_expire_hours)
    else:
        expires = now + timedelta(minutes=settings.password_reset_expire_minutes)
    # Only the newest link for a purpose is valid.
    db.query(AuthToken).filter(
        AuthToken.user_id == user.id,
        AuthToken.purpose == purpose,
        AuthToken.used_at.is_(None),
    ).update({AuthToken.used_at: now}, synchronize_session=False)
    plain = generate_opaque_token("st_")
    row = AuthToken(
        user_id=user.id,
        purpose=purpose,
        token_hash=hash_token(plain),
        expires_at=expires,
        created_at=now,
    )
    db.add(row)
    return plain, row


def request_email_verification(
    db: Session, *, email: str, ip_address: str | None = None
) -> TokenIssueResult:
    user = db.query(User).filter(User.email == email.strip().lower()).first()
    if user is None or user.email_verified_at is not None:
        # Do not reveal whether the address exists.
        return TokenIssueResult()
    cooldown = _cooldown_remaining(
        db, user, "email_verification", settings.email_verification_cooldown_seconds
    )
    if cooldown:
        return TokenIssueResult(retry_after_seconds=cooldown)
    request_count = (
        db.query(AuthToken)
        .filter(
            AuthToken.user_id == user.id,
            AuthToken.purpose == "email_verification",
            AuthToken.created_at
            >= utcnow() - timedelta(hours=1),
        )
        .count()
    )
    if request_count >= settings.email_verification_max_requests_per_hour:
        return TokenIssueResult()
    plain, _ = _issue_one_time_token(db, user, "email_verification")
    audit_service.record(
        db,
        "email_verification_requested",
        actor=user,
        target_type="user",
        target_id=user.id,
        ip_address=ip_address,
    )
    db.commit()
    return TokenIssueResult(token=plain)


def confirm_email_verification(
    db: Session, *, token: str, ip_address: str | None = None
) -> User:
    now = utcnow()
    row = (
        db.query(AuthToken)
        .filter(
            AuthToken.token_hash == hash_token(token.strip()),
            AuthToken.purpose == "email_verification",
        )
        .first()
    )
    if row is None or row.used_at is not None:
        raise AuthError(400, "This verification link is invalid or has already been used")
    if row.expires_at <= now:
        raise AuthError(400, "This verification link has expired")
    user = db.get(User, row.user_id)
    if user is None:
        raise AuthError(400, "This verification link is invalid or has expired")
    row.used_at = now
    if user.email_verified_at is None:
        user.email_verified_at = now
    audit_service.record(
        db,
        "email_verified",
        actor=user,
        target_type="user",
        target_id=user.id,
        ip_address=ip_address,
    )
    db.commit()
    db.refresh(user)
    return user


def request_password_reset(
    db: Session, *, email: str, ip_address: str | None = None
) -> TokenIssueResult:
    user = db.query(User).filter(User.email == email.strip().lower()).first()
    if user is None or user.disabled_at is not None:
        return TokenIssueResult()
    cooldown = _cooldown_remaining(
        db, user, "password_reset", settings.password_reset_cooldown_seconds
    )
    if cooldown:
        return TokenIssueResult(retry_after_seconds=cooldown)
    request_count = (
        db.query(AuthToken)
        .filter(
            AuthToken.user_id == user.id,
            AuthToken.purpose == "password_reset",
            AuthToken.created_at >= utcnow() - timedelta(hours=1),
        )
        .count()
    )
    if request_count >= settings.password_reset_max_requests_per_hour:
        return TokenIssueResult()
    plain, _ = _issue_one_time_token(db, user, "password_reset")
    audit_service.record(
        db,
        "password_reset_requested",
        actor=user,
        target_type="user",
        target_id=user.id,
        ip_address=ip_address,
    )
    db.commit()
    return TokenIssueResult(token=plain)


def confirm_password_reset(
    db: Session,
    *,
    token: str,
    new_password: str,
    ip_address: str | None = None,
) -> User:
    errors = password_policy_errors(new_password)
    if errors:
        raise AuthError(422, "; ".join(errors))
    now = utcnow()
    row = (
        db.query(AuthToken)
        .filter(
            AuthToken.token_hash == hash_token(token.strip()),
            AuthToken.purpose == "password_reset",
        )
        .first()
    )
    if row is None or row.used_at is not None or row.expires_at <= now:
        raise AuthError(400, "This password reset link is invalid or has expired")
    user = db.get(User, row.user_id)
    if user is None or user.disabled_at is not None:
        raise AuthError(400, "This password reset link is invalid or has expired")

    row.used_at = now
    user.hashed_password = hash_password(new_password)
    user.failed_login_attempts = 0
    user.locked_until = None
    _invalidate_sessions(db, user)
    audit_service.record(
        db,
        "password_reset",
        actor=user,
        target_type="user",
        target_id=user.id,
        ip_address=ip_address,
    )
    db.commit()
    db.refresh(user)
    return user


def change_password(
    db: Session,
    *,
    user: User,
    current_password: str,
    new_password: str,
    ip_address: str | None = None,
    user_agent: str | None = None,
) -> tuple[str, str]:
    if not verify_password(current_password, user.hashed_password):
        raise AuthError(400, "Current password is incorrect")
    errors = password_policy_errors(new_password)
    if errors:
        raise AuthError(422, "; ".join(errors))
    if verify_password(new_password, user.hashed_password):
        raise AuthError(400, "Choose a password that differs from the current one")
    user.hashed_password = hash_password(new_password)
    _invalidate_sessions(db, user)
    audit_service.record(
        db,
        "password_changed",
        actor=user,
        target_type="user",
        target_id=user.id,
        ip_address=ip_address,
    )
    access, refresh = issue_session(
        db, user, ip_address=ip_address, user_agent=user_agent
    )
    db.commit()
    return access, refresh


def _invalidate_sessions(db: Session, user: User) -> None:
    now = utcnow()
    db.query(RefreshToken).filter(
        RefreshToken.user_id == user.id, RefreshToken.revoked_at.is_(None)
    ).update({RefreshToken.revoked_at: now}, synchronize_session=False)
    user.token_version += 1


def list_users(
    db: Session,
    *,
    search: str | None,
    role: str | None,
    locked: bool | None,
    page: int,
    page_size: int,
) -> tuple[list[dict], int]:
    now = utcnow()
    query = db.query(User)
    if search:
        pattern = f"%{search.strip().lower()}%"
        query = query.filter(
            User.email.ilike(pattern) | User.name.ilike(pattern)
        )
    if role:
        query = query.filter(User.role == role)
    if locked is True:
        query = query.filter(
            (User.locked_until.is_not(None) & (User.locked_until > now))
            | (User.disabled_at.is_not(None))
        )
    elif locked is False:
        query = query.filter(
            (User.locked_until.is_(None) | (User.locked_until <= now))
            & User.disabled_at.is_(None)
        )
    total = query.count()
    rows = (
        query.order_by(User.created_at.desc(), User.id.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
        .all()
    )
    return [serialize_user(user) for user in rows], total


def update_user(
    db: Session,
    *,
    actor: User,
    target: User,
    role: str | None,
    is_locked: bool | None,
    ip_address: str | None = None,
) -> dict:
    if target.id == actor.id and (role is not None or is_locked is not None):
        raise AuthError(400, "Administrators cannot change their own role or lock state")
    if role is not None:
        if role not in {"citizen", "admin"}:
            raise AuthError(422, "Role must be citizen or admin")
        if role != target.role:
            if target.role == "admin" and role != "admin":
                remaining = (
                    db.query(User.id)
                    .filter(User.role == "admin", User.id != target.id)
                    .count()
                )
                if remaining == 0:
                    raise AuthError(409, "At least one administrator account must remain")
            previous = target.role
            target.role = role
            # Role changes take effect immediately; bump the version so old
            # tokens are rejected and the client re-authenticates.
            target.token_version += 1
            audit_service.record(
                db,
                "user_role_changed",
                actor=actor,
                target_type="user",
                target_id=target.id,
                detail=f"{previous} -> {role}",
                ip_address=ip_address,
            )
    if is_locked is not None:
        if is_locked:
            target.disabled_at = utcnow()
            target.locked_until = None
            _invalidate_sessions(db, target)
            audit_service.record(
                db,
                "user_locked",
                actor=actor,
                target_type="user",
                target_id=target.id,
                detail="Account disabled by an administrator",
                ip_address=ip_address,
            )
        else:
            target.disabled_at = None
            target.locked_until = None
            target.failed_login_attempts = 0
            audit_service.record(
                db,
                "user_unlocked",
                actor=actor,
                target_type="user",
                target_id=target.id,
                detail="Account re-enabled by an administrator",
                ip_address=ip_address,
            )
    db.commit()
    db.refresh(target)
    return serialize_user(target)


def list_audit_logs(
    db: Session,
    *,
    action: str | None,
    actor_id: int | None,
    page: int,
    page_size: int,
) -> tuple[list[dict], int]:
    from app.models import AuditLog

    query = db.query(AuditLog)
    if action:
        query = query.filter(AuditLog.action == action)
    if actor_id is not None:
        query = query.filter(AuditLog.actor_id == actor_id)
    total = query.count()
    rows = (
        query.order_by(AuditLog.created_at.desc(), AuditLog.id.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
        .all()
    )
    items = [
        {
            "id": row.id,
            "actor_id": row.actor_id,
            "actor_email": row.actor_email,
            "actor_role": row.actor_role,
            "action": row.action,
            "target_type": row.target_type,
            "target_id": row.target_id,
            "detail": row.detail,
            "ip_address": row.ip_address,
            "created_at": row.created_at,
        }
        for row in rows
    ]
    return items, total


def expose_token(plain: str | None) -> str | None:
    """Only development responses include tokens that are not being emailed."""
    return plain if settings.dev_auth_tokens_enabled else None


def session_payload(
    user: User, access: str | None, refresh: str | None
) -> dict:
    return {
        "access_token": access,
        "refresh_token": refresh,
        "token_type": "bearer",
        "expires_in": access_token_expires_in(),
        "user": serialize_user(user),
    }
