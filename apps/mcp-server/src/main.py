from mcp.server.transport_security import TransportSecuritySettings
from starlette.applications import Starlette
from starlette.requests import Request
from starlette.responses import JSONResponse
from starlette.routing import Route
from starlette.types import ASGIApp, Receive, Scope, Send

from src import tools  # noqa: F401 — registers all MCP tools
from src._mcp import mcp
from src.config import settings
from src.tools._client import set_request_token


def _build_transport_security() -> TransportSecuritySettings:
    allowed_hosts = [
        "localhost",
        "localhost:*",
        "127.0.0.1",
        "127.0.0.1:*",
        "mcp",
        "mcp:*",
        "mcp-server",
        "mcp-server:*",
    ]
    for raw_host in settings.allowed_hosts.split(","):
        host = raw_host.strip()
        if host:
            allowed_hosts.append(host)
            if ":" not in host:
                allowed_hosts.append(f"{host}:*")

    allowed_origins = [
        "http://localhost:*",
        "http://127.0.0.1:*",
        "http://mcp:*",
        "http://mcp-server:*",
    ]
    for raw_origin in settings.allowed_origins.split(","):
        origin = raw_origin.strip()
        if origin:
            allowed_origins.append(origin)

    return TransportSecuritySettings(
        enable_dns_rebinding_protection=True,
        allowed_hosts=allowed_hosts,
        allowed_origins=allowed_origins,
    )


class BearerTokenMiddleware:
    """Extract per-request Bearer token from Authorization header into ContextVar."""

    def __init__(self, app: ASGIApp):
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send):
        if scope["type"] == "http":
            headers = dict(scope.get("headers", []))
            auth = headers.get(b"authorization", b"").decode()
            if auth.startswith("Bearer "):
                set_request_token(auth[7:].strip() or None)
            else:
                set_request_token(None)
        await self.app(scope, receive, send)


async def health(_request: Request) -> JSONResponse:
    return JSONResponse({"status": "ok"})


mcp_app: Starlette = mcp.streamable_http_app(
    json_response=True,
    transport_security=_build_transport_security(),
)
mcp_app.routes.insert(0, Route("/health", health, methods=["GET"]))
mcp_app.add_middleware(BearerTokenMiddleware)

main = mcp_app
