"""Reference MCP tools wrapping /health and /api/items via in-process ASGI calls."""
from __future__ import annotations

from typing import TYPE_CHECKING

from src.mcp._client import api_delete, api_get, api_patch, api_post

if TYPE_CHECKING:
    from fastmcp import FastMCP


async def api_health() -> dict:
    """Check whether the FastAPI service is healthy."""
    result = await api_get("/health", require_auth=False)
    return result if isinstance(result, dict) else {"status": "ok"}


async def list_items(skip: int = 0, limit: int = 100) -> list[dict]:
    """List items owned by the authenticated user (bounded pagination)."""
    result = await api_get("/api/items/", params={"skip": skip, "limit": min(max(limit, 1), 100)})
    return result if isinstance(result, list) else []


async def get_item(item_id: int) -> dict:
    """Fetch a single item by ID for the authenticated user."""
    result = await api_get(f"/api/items/{item_id}")
    return result if isinstance(result, dict) else {}


async def create_item(title: str, description: str | None = None) -> dict:
    """Create a new item owned by the authenticated user."""
    payload: dict[str, str] = {"title": title}
    if description is not None:
        payload["description"] = description
    result = await api_post("/api/items/", json=payload)
    return result if isinstance(result, dict) else {}


async def update_item(
    item_id: int,
    title: str | None = None,
    description: str | None = None,
    is_completed: bool | None = None,
) -> dict:
    """Update an existing item owned by the authenticated user."""
    payload: dict[str, str | bool] = {}
    if title is not None:
        payload["title"] = title
    if description is not None:
        payload["description"] = description
    if is_completed is not None:
        payload["is_completed"] = is_completed
    return await api_patch(f"/api/items/{item_id}", json=payload)


async def delete_item(item_id: int) -> dict[str, bool]:
    """Delete an item by ID for the authenticated user."""
    await api_delete(f"/api/items/{item_id}")
    return {"deleted": True}


def register_item_tools(mcp: FastMCP) -> None:
    """Register all reference item and health tools onto the FastMCP server."""
    for tool_fn in (api_health, list_items, get_item, create_item, update_item, delete_item):
        mcp.tool()(tool_fn)
