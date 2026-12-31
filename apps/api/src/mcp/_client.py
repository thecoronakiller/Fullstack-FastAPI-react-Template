"""In-process ASGI HTTP client for MCP tools (no outbound network hops)."""
from __future__ import annotations

import asyncio
import concurrent.futures
import contextvars
from typing import Any

import httpx
from fastapi import FastAPI
from fastmcp.server.dependencies import get_access_token

_BASE_URL = "http://app.internal"
_request_token: contextvars.ContextVar[str | None] = contextvars.ContextVar("_mcp_request_token", default=None)
_mounted_app: FastAPI | None = None


def set_app(app: FastAPI) -> None:
    """Register the FastAPI application used for in-process ASGI tool calls."""
    global _mounted_app
    _mounted_app = app


def get_app() -> FastAPI:
    """Return the registered FastAPI application."""
    if _mounted_app is None:
        raise RuntimeError("MCP client app is not initialized; call mount_mcp(app) first.")
    return _mounted_app


def _resolve_token(*, require_auth: bool) -> str | None:
    token = _request_token.get()
    if token:
        return token
    access_token = get_access_token()
    if access_token is not None and access_token.token:
        return access_token.token
    if require_auth:
        raise PermissionError("Authorization Bearer token is required")
    return None


def _headers(*, require_auth: bool) -> dict[str, str]:
    token = _resolve_token(require_auth=require_auth)
    return {"Authorization": f"Bearer {token}"} if token else {}


async def _dispatch_async(
    method: str,
    path: str,
    *,
    json: Any = None,
    params: dict[str, Any] | None = None,
    require_auth: bool = True,
) -> httpx.Response:
    transport = httpx.ASGITransport(app=get_app())
    clean_params = {k: v for k, v in (params or {}).items() if v is not None}
    async with httpx.AsyncClient(
        transport=transport,
        base_url=_BASE_URL,
        timeout=30.0,
        follow_redirects=False,
    ) as client:
        return await client.request(
            method,
            path,
            headers=_headers(require_auth=require_auth),
            json=json,
            params=clean_params,
        )


def _dispatch(
    method: str,
    path: str,
    *,
    json: Any = None,
    params: dict[str, Any] | None = None,
    require_auth: bool = True,
) -> httpx.Response:
    try:
        asyncio.get_running_loop()
    except RuntimeError:
        return asyncio.run(_dispatch_async(method, path, json=json, params=params, require_auth=require_auth))

    ctx = contextvars.copy_context()
    with concurrent.futures.ThreadPoolExecutor(max_workers=1) as pool:
        return pool.submit(
            ctx.run,
            asyncio.run,
            _dispatch_async(method, path, json=json, params=params, require_auth=require_auth),
        ).result()


def api_get(path: str, params: dict[str, Any] | None = None, *, require_auth: bool = True) -> Any:
    resp = _dispatch("GET", path, params=params, require_auth=require_auth)
    resp.raise_for_status()
    return resp.json()


def api_post(path: str, json: dict[str, Any] | None = None) -> Any:
    resp = _dispatch("POST", path, json=json)
    resp.raise_for_status()
    return resp.json()


def api_patch(path: str, json: dict[str, Any] | None = None) -> Any:
    resp = _dispatch("PATCH", path, json=json)
    resp.raise_for_status()
    return resp.json()


def api_delete(path: str) -> None:
    resp = _dispatch("DELETE", path)
    if resp.status_code != 204:
        resp.raise_for_status()
