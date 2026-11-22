"""Password hashing, password policy and JWT helpers."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
import hashlib
import secrets
import uuid

import bcrypt
import jwt

from app.core.config import settings

# A fixed hash used to keep failed-login timing similar for unknown accounts.
_DUMMY_HASH = bcrypt.hashpw(b"sevatrack-dummy-password", bcrypt.gensalt()).decode("utf-8")


def hash_password(password: str) -> str:
    return bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")


def verify_password(plain_password: str, hashed_password: str) -> bool:
    try:
        return bcrypt.checkpw(
            plain_password.encode("utf-8"), hashed_password.encode("utf-8")
        )
    except (ValueError, TypeError):
        return False


def dummy_password_check(password: str) -> None:
    """Burn comparable time when the email does not exist (anti-enumeration)."""
    try:
        bcrypt.checkpw(password.encode("utf-8"), _DUMMY_HASH.encode("utf-8"))
    except (ValueError, TypeError):
        pass


def password_policy_errors(password: str) -> list[str]:
    """Return human-readable policy violations, empty when the password is strong."""
    errors: list[str] = []
    minimum = settings.password_min_length
    if len(password or "") < minimum:
        errors.append(f"Password must be at least {minimum} characters long")
    if not any(ch.islower() for ch in password):
        errors.append("Password must contain a lowercase letter")
    if not any(ch.isupper() for ch in password):
        errors.append("Password must contain an uppercase letter")
    if not any(ch.isdigit() for ch in password):
        errors.append("Password must contain a digit")
    if password.lower() in {"password", "admin12345", "changeme"}:
        errors.append("Password is too common")
    return errors


def create_access_token(
    subject: str,
    role: str,
    expires_minutes: int | None = None,
    *,
    version: int = 0,
) -> str:
    now = datetime.now(timezone.utc)
    expire = now + timedelta(minutes=expires_minutes or settings.access_token_expire_minutes)
    payload = {
        "sub": subject,
        "role": role,
        "ver": version,
        "typ": "access",
        "jti": uuid.uuid4().hex,
        "exp": expire,
        "iat": now,
    }
    return jwt.encode(payload, settings.secret_key, algorithm=settings.jwt_algorithm)


def decode_access_token(token: str) -> dict:
    payload = jwt.decode(
        token,
        settings.secret_key,
        algorithms=[settings.jwt_algorithm],
        options={"require": ["exp", "iat", "sub"]},
    )
    if payload.get("typ", "access") != "access":
        raise jwt.InvalidTokenError("Unexpected token type")
    return payload


def access_token_expires_in() -> int:
    return settings.access_token_expire_minutes * 60


def generate_opaque_token(prefix: str = "") -> str:
    return f"{prefix}{secrets.token_urlsafe(32)}"


def hash_token(token: str) -> str:
    """One-way hash for at-rest storage of refresh and one-time tokens."""
    return hashlib.sha256(token.encode("utf-8")).hexdigest()
