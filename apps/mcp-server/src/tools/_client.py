"""HTTP client forwarding per-request Bearer tokens to the backend API."""
import contextvars
from urllib.parse import urlsplit

import httpx

from src.config import settings

_request_token: contextvars.ContextVar[str | None] = contextvars.ContextVar("_request_token", default=None)


def set_request_token(token: str | None) -> None:
    _request_token.set(token)


def _validated_api_url() -> str:
    raw = (settings.api_url or "").strip().rstrip("/")
    parsed = urlsplit(raw)
    if parsed.scheme.lower() not in {"http", "https"} or not parsed.hostname:
        raise ValueError("Invalid MCP_API_URL configuration")
    if parsed.username or parsed.password:
        raise ValueError("MCP_API_URL must not contain embedded credentials")
    return raw


def _headers(*, require_auth: bool = True) -> dict[str, str]:
    token = _request_token.get()
    if not token:
        if require_auth:
            raise PermissionError("Authorization Bearer token is required")
        return {}
    return {"Authorization": f"Bearer {token}"}


def api_get(path: str, params: dict | None = None, *, require_auth: bool = True) -> list | dict:
    clean_params = {k: v for k, v in (params or {}).items() if v is not None}
    resp = httpx.get(
        f"{_validated_api_url()}{path}",
        headers=_headers(require_auth=require_auth),
        params=clean_params,
        timeout=15.0,
        follow_redirects=False,
    )
    resp.raise_for_status()
    return resp.json()


def api_post(path: str, json: dict | None = None) -> dict | list:
    resp = httpx.post(
        f"{_validated_api_url()}{path}",
        headers=_headers(),
        json=json,
        timeout=15.0,
        follow_redirects=False,
    )
    resp.raise_for_status()
    return resp.json()


def api_patch(path: str, json: dict | None = None) -> dict:
    resp = httpx.patch(
        f"{_validated_api_url()}{path}",
        headers=_headers(),
        json=json,
        timeout=15.0,
        follow_redirects=False,
    )
    resp.raise_for_status()
    return resp.json()


def api_delete(path: str) -> None:
    resp = httpx.delete(
        f"{_validated_api_url()}{path}",
        headers=_headers(),
        timeout=15.0,
        follow_redirects=False,
    )
    if resp.status_code != 204:
        resp.raise_for_status()
