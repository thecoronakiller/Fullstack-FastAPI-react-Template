"""Reference MCP tools wrapping the backend /api/items and /health endpoints."""
from src._mcp import mcp
from src.tools._client import api_delete, api_get, api_patch, api_post


@mcp.tool()
def api_health() -> dict:
    """Check whether the backend FastAPI service is healthy."""
    result = api_get("/health", require_auth=False)
    return result if isinstance(result, dict) else {"status": "ok"}


@mcp.tool()
def list_items(skip: int = 0, limit: int = 100) -> list[dict]:
    """List items owned by the authenticated user (bounded pagination)."""
    result = api_get("/api/items/", params={"skip": skip, "limit": min(max(limit, 1), 100)})
    return result if isinstance(result, list) else []


@mcp.tool()
def get_item(item_id: int) -> dict:
    """Fetch a single item by ID for the authenticated user."""
    result = api_get(f"/api/items/{item_id}")
    return result if isinstance(result, dict) else {}


@mcp.tool()
def create_item(title: str, description: str | None = None) -> dict:
    """Create a new item owned by the authenticated user."""
    payload: dict[str, str | None] = {"title": title}
    if description is not None:
        payload["description"] = description
    result = api_post("/api/items/", json=payload)
    return result if isinstance(result, dict) else {}


@mcp.tool()
def update_item(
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
    return api_patch(f"/api/items/{item_id}", json=payload)


@mcp.tool()
def delete_item(item_id: int) -> dict[str, bool]:
    """Delete an item by ID for the authenticated user."""
    api_delete(f"/api/items/{item_id}")
    return {"deleted": True}
