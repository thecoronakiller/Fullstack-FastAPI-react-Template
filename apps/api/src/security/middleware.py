"""Pure-ASGI security middlewares (safe for SSE / streaming MCP responses)."""
from __future__ import annotations

import json
from typing import Any

from starlette.requests import Request
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from src.security.rate_limit import get_client_ip, hit_rate_limit


class _BodyTooLargeError(Exception):
    """Raised internally when a streamed request body exceeds max_bytes."""


async def _send_json_error(
    send: Send,
    status_code: int,
    detail: str,
    extra_headers: list[tuple[bytes, bytes]] | None = None,
) -> None:
    body = json.dumps({"detail": detail}).encode("utf-8")
    headers: list[tuple[bytes, bytes]] = [
        (b"content-type", b"application/json"),
        (b"content-length", str(len(body)).encode("ascii")),
    ]
    if extra_headers:
        headers.extend(extra_headers)
    await send({"type": "http.response.start", "status": status_code, "headers": headers})
    await send({"type": "http.response.body", "body": body})


def _get_header(scope: Scope, name: bytes) -> str | None:
    target = name.lower()
    for key, value in scope.get("headers", ()):
        if key.lower() == target:
            return value.decode("latin-1")
    return None


class MaxBodySizeMiddleware:
    """Reject HTTP requests whose Content-Length or streamed body exceeds max_bytes."""

    def __init__(self, app: ASGIApp, max_bytes: int) -> None:
        self.app = app
        self.max_bytes = max_bytes

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        content_length_raw = _get_header(scope, b"content-length")
        if content_length_raw is not None:
            try:
                content_length = int(content_length_raw.strip())
            except ValueError:
                await _send_json_error(send, 400, "Invalid Content-Length header")
                return
            if content_length < 0:
                await _send_json_error(send, 400, "Invalid Content-Length header")
                return
            if content_length > self.max_bytes:
                await _send_json_error(send, 413, "Request body too large")
                return

        received = 0
        response_started = False

        async def limited_receive() -> Message:
            nonlocal received
            message = await receive()
            if message["type"] == "http.request":
                chunk = message.get("body", b"")
                received += len(chunk)
                if received > self.max_bytes:
                    raise _BodyTooLargeError()
            return message

        async def tracking_send(message: Message) -> None:
            nonlocal response_started
            if message["type"] == "http.response.start":
                response_started = True
            await send(message)

        try:
            await self.app(scope, limited_receive, tracking_send)
        except _BodyTooLargeError:
            if not response_started:
                await _send_json_error(send, 413, "Request body too large")


class McpRateLimitMiddleware:
    """Apply moving-window per-client rate limiting to /mcp endpoints."""

    def __init__(self, app: ASGIApp, rate_limit: str) -> None:
        self.app = app
        self.rate_limit = rate_limit

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] == "http" and scope.get("path", "").startswith("/mcp"):
            client_ip = get_client_ip(Request(scope))
            if not hit_rate_limit("mcp", client_ip, self.rate_limit):
                await _send_json_error(
                    send,
                    429,
                    "Rate limit exceeded",
                    extra_headers=[(b"retry-after", b"60")],
                )
                return
        await self.app(scope, receive, send)


class SecurityHeadersMiddleware:
    """Inject security and cache-control headers on every HTTP response."""

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        path: str = scope.get("path", "")

        async def send_with_headers(message: Message) -> None:
            if message["type"] == "http.response.start":
                raw_headers: list[tuple[bytes, bytes]] = list(message.get("headers", ()))
                header_map: dict[bytes, Any] = {
                    b"x-content-type-options": b"nosniff",
                    b"x-frame-options": b"DENY",
                    b"referrer-policy": b"strict-origin-when-cross-origin",
                    b"permissions-policy": b"camera=(), microphone=(), geolocation=()",
                }
                if not path.startswith(("/docs", "/redoc")):
                    header_map[b"content-security-policy"] = b"default-src 'none'; frame-ancestors 'none'"
                if path.startswith(("/api/", "/mcp")):
                    header_map[b"cache-control"] = b"no-store"
                    header_map[b"pragma"] = b"no-cache"

                filtered = [(k, v) for k, v in raw_headers if k.lower() not in header_map]
                filtered.extend(header_map.items())
                message = {**message, "headers": filtered}
            await send(message)

        await self.app(scope, receive, send_with_headers)
