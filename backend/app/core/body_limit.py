"""Reject request bodies that exceed a configured byte limit.

``Content-Length`` is advisory: a chunked request can omit it or declare a small
value and still stream an unbounded body. This middleware counts the bytes the
application actually receives and aborts with ``413`` once the limit is crossed,
before the body is buffered in full.

Overflow is signalled by ending the body early rather than by raising: the
application's parser then fails on truncated input, and its response is
suppressed in favour of a single ``413``. Raising through ``receive`` is not
enough because body parsers may convert that exception into a ``400``.
"""
from __future__ import annotations

from starlette.types import ASGIApp, Message, Receive, Scope, Send

from app.core.config import settings

DETAIL = "Request body is too large"


async def _reject(send: Send) -> None:
    body = b'{"detail":"' + DETAIL.encode("latin-1") + b'"}'
    await send(
        {
            "type": "http.response.start",
            "status": 413,
            "headers": [
                (b"content-type", b"application/json"),
                (b"content-length", str(len(body)).encode("latin-1")),
                (b"connection", b"close"),
            ],
        }
    )
    await send({"type": "http.response.body", "body": body})


class RequestBodyLimitMiddleware:
    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        limit = settings.max_request_bytes
        if limit <= 0:
            await self.app(scope, receive, send)
            return

        headers = {name.lower(): value for name, value in scope.get("headers", [])}
        declared = headers.get(b"content-length")
        if declared and declared.isdigit() and int(declared) > limit:
            await _reject(send)
            return

        received = 0
        exceeded = False
        response_started = False

        async def limited_receive() -> Message:
            nonlocal received, exceeded
            if exceeded:
                return {"type": "http.request", "body": b"", "more_body": False}
            message = await receive()
            if message["type"] == "http.request":
                received += len(message.get("body", b""))
                if received > limit:
                    exceeded = True
                    return {"type": "http.request", "body": b"", "more_body": False}
            return message

        async def limited_send(message: Message) -> None:
            nonlocal response_started
            if exceeded:
                # The parser is responding to truncated input; replace it.
                return
            if message["type"] == "http.response.start":
                response_started = True
            await send(message)

        try:
            await self.app(scope, limited_receive, limited_send)
        except Exception:
            if not exceeded:
                raise
        finally:
            if exceeded and not response_started:
                await _reject(send)
