"""Resolve the client address used for audit logs and rate limiting.

Forwarded headers are attacker-controlled unless the application is explicitly
deployed behind a proxy that overwrites them. Only ``X-Forwarded-For`` is
consulted, and only when ``TRUST_PROXY_HEADERS`` is enabled for that deployment.
Any other forwarded header is ignored.
"""
from __future__ import annotations

from ipaddress import ip_address

from fastapi import Request

from app.core.config import settings

_UNKNOWN = "unknown"


def _clean(value: str | None) -> str | None:
    candidate = (value or "").strip()
    if not candidate:
        return None
    try:
        return str(ip_address(candidate))
    except ValueError:
        return None


def resolve_client_ip(request: Request | None) -> str | None:
    if request is None:
        return None
    if settings.trust_proxy_headers:
        forwarded = request.headers.get("x-forwarded-for")
        if forwarded:
            # The left-most entry is the original client; the remainder are
            # proxy hops. Reject malformed values rather than trusting them.
            client = _clean(forwarded.split(",", 1)[0])
            if client:
                return client[:64]
    if request.client and request.client.host:
        return request.client.host[:64]
    return None


def rate_limit_key(request: Request) -> str:
    """Stable key for rate limiting, never empty."""
    return resolve_client_ip(request) or _UNKNOWN
