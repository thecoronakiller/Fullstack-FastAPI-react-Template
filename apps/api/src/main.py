from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from slowapi import _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded

from src.config import settings
from src.dependencies import limiter
from src.mcp.setup import mount_mcp
from src.routers import auth, items
from src.security.middleware import (
    MaxBodySizeMiddleware,
    McpRateLimitMiddleware,
    SecurityHeadersMiddleware,
)

app = FastAPI(
    title="Fullstack Template API",
    version="0.1.0",
    docs_url=None if settings.is_production else "/docs",
    redoc_url=None if settings.is_production else "/redoc",
    openapi_url=None if settings.is_production else "/openapi.json",
)

app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)  # type: ignore[arg-type]

_MCP_RATE_LIMIT = (
    f"{settings.api_rate_limit_per_minute}/minute"
    if settings.is_production
    else f"{max(settings.api_rate_limit_per_minute, 600)}/minute"
)

# Starlette wraps middleware in reverse registration order: the last one added runs outermost.
app.add_middleware(McpRateLimitMiddleware, rate_limit=_MCP_RATE_LIMIT)
app.add_middleware(MaxBodySizeMiddleware, max_bytes=settings.max_request_body_bytes)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PATCH", "PUT", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type"],
)
app.add_middleware(SecurityHeadersMiddleware)

app.include_router(auth.router, prefix="/api/auth", tags=["auth"])
app.include_router(items.router, prefix="/api/items", tags=["items"])

mount_mcp(app)


@app.get("/health", tags=["system"])
def health() -> dict[str, str]:
    return {"status": "ok"}
