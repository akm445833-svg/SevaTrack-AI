"""Configurable in-process API rate limiting.

Suitable for a single instance. A multi-instance deployment should move the
counter to a shared store (for example Redis); the interface is intentionally
small to make that swap straightforward.
"""
from __future__ import annotations

from collections import deque
import math
import threading
import time

from fastapi import Request
from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware, RequestResponseEndpoint
from starlette.responses import Response

from app.core.client_ip import rate_limit_key
from app.core.config import settings

WINDOW_SECONDS = 60.0
_EXEMPT_PATHS = {"/", "/health", "/docs", "/redoc", "/openapi.json"}


class SlidingWindowLimiter:
    def __init__(self) -> None:
        self._events: dict[str, deque[float]] = {}
        self._lock = threading.Lock()

    def hit(self, key: str, limit: int) -> tuple[bool, int, int]:
        now = time.monotonic()
        cutoff = now - WINDOW_SECONDS
        with self._lock:
            bucket = self._events.setdefault(key, deque())
            while bucket and bucket[0] <= cutoff:
                bucket.popleft()
            if len(bucket) >= limit:
                retry_after = max(1, int(math.ceil(WINDOW_SECONDS - (now - bucket[0]))))
                return False, 0, retry_after
            bucket.append(now)
            return True, max(0, limit - len(bucket)), 0

    def reset(self) -> None:
        with self._lock:
            self._events.clear()


limiter = SlidingWindowLimiter()


class RateLimitMiddleware(BaseHTTPMiddleware):
    async def dispatch(
        self, request: Request, call_next: RequestResponseEndpoint
    ) -> Response:
        if not settings.rate_limit_enabled or request.method == "OPTIONS":
            return await call_next(request)
        path = request.url.path
        if path in _EXEMPT_PATHS or path.startswith("/docs") or path.startswith("/redoc"):
            return await call_next(request)

        is_auth = path.startswith(f"{settings.api_v1_prefix}/auth/")
        is_assistant = path.startswith(f"{settings.api_v1_prefix}/assistant/")
        is_email_verification = path in {
            f"{settings.api_v1_prefix}/auth/verify-email/request",
            f"{settings.api_v1_prefix}/auth/verify-email/confirm",
        }
        is_password_reset = path in {
            f"{settings.api_v1_prefix}/auth/password-reset/request",
            f"{settings.api_v1_prefix}/auth/password-reset/confirm",
        }
        if is_email_verification:
            limit = settings.email_verification_rate_limit_per_minute
            scope = f"email-verification:{path}"
        elif is_password_reset:
            limit = settings.password_reset_rate_limit_per_minute
            scope = f"password-reset:{path}"
        elif is_assistant:
            limit = settings.assistant_rate_limit_per_minute
            scope = "assistant"
        else:
            limit = (
                settings.auth_rate_limit_per_minute
                if is_auth
                else settings.api_rate_limit_per_minute
            )
            scope = "auth" if is_auth else "api"
        if limit <= 0:
            return await call_next(request)

        client = rate_limit_key(request)
        allowed, remaining, retry_after = limiter.hit(f"{scope}:{client}", limit)
        if not allowed:
            return JSONResponse(
                status_code=429,
                content={
                    "detail": "Too many requests. Please slow down and try again shortly."
                },
                headers={"Retry-After": str(retry_after)},
            )
        response = await call_next(request)
        response.headers["X-RateLimit-Limit"] = str(limit)
        response.headers["X-RateLimit-Remaining"] = str(remaining)
        return response


def reset_rate_limits() -> None:
    limiter.reset()
