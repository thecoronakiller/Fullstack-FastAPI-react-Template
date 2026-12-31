"""Integration tests for FastAPI's built-in MCP server mounted at /mcp."""
from __future__ import annotations

import json
from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient

from src.db.session import get_db
from src.main import app
from src.mcp._client import _headers as mcp_headers
from src.services.auth_service import create_access_token, register_user

_MCP_HEADERS = {
    "Content-Type": "application/json",
    "Accept": "application/json, text/event-stream",
}


def _parse_mcp_response(text: str) -> dict:
    stripped = text.strip()
    if stripped.startswith("{"):
        return json.loads(stripped)
    for line in stripped.splitlines():
        if line.startswith("data:"):
            payload = line.removeprefix("data:").strip()
            if payload:
                return json.loads(payload)
    raise AssertionError(f"Could not parse MCP response: {text!r}")


def _call_tool(client: TestClient, token: str, name: str, arguments: dict) -> dict:
    resp = client.post(
        "/mcp",
        headers={**_MCP_HEADERS, "Authorization": f"Bearer {token}"},
        json={
            "jsonrpc": "2.0",
            "id": 1,
            "method": "tools/call",
            "params": {"name": name, "arguments": arguments},
        },
    )
    assert resp.status_code == 200, resp.text
    return _parse_mcp_response(resp.text)["result"]


@pytest.fixture()
def mcp_env(db):
    def _override_db():
        yield db

    app.dependency_overrides[get_db] = _override_db
    user_a = register_user(db, "mcpa@test.com", "mcpa", "MCP User A", "pass1234")
    user_b = register_user(db, "mcpb@test.com", "mcpb", "MCP User B", "pass1234")
    token_a = create_access_token(user_a.id)
    token_b = create_access_token(user_b.id)

    with patch("src.mcp.auth.SessionLocal", return_value=db), patch.object(db, "close"):
        with TestClient(app, base_url="http://127.0.0.1:8000") as client:
            yield client, token_a, token_b
    app.dependency_overrides.clear()


def test_mcp_requires_valid_bearer_token(mcp_env):
    client, _, _ = mcp_env
    body = {"jsonrpc": "2.0", "id": 1, "method": "tools/list", "params": {}}

    assert client.post("/mcp", headers=_MCP_HEADERS, json=body).status_code == 401
    assert (
        client.post("/mcp", headers={**_MCP_HEADERS, "Authorization": "Bearer bad-token"}, json=body).status_code
        == 401
    )


def test_mcp_tools_list(mcp_env):
    client, token_a, _ = mcp_env
    resp = client.post(
        "/mcp",
        headers={**_MCP_HEADERS, "Authorization": f"Bearer {token_a}"},
        json={"jsonrpc": "2.0", "id": 1, "method": "tools/list", "params": {}},
    )
    assert resp.status_code == 200, resp.text
    names = {t["name"] for t in _parse_mcp_response(resp.text)["result"]["tools"]}
    assert names == {"api_health", "list_items", "get_item", "create_item", "update_item", "delete_item"}


def test_mcp_item_crud_and_idor_isolation(mcp_env):
    client, token_a, token_b = mcp_env

    health = _call_tool(client, token_a, "api_health", {})
    assert health["isError"] is False
    assert json.loads(health["content"][0]["text"]) == {"status": "ok"}

    created_res = _call_tool(client, token_a, "create_item", {"title": "MCP Item", "description": "Created via MCP"})
    assert created_res["isError"] is False
    created = json.loads(created_res["content"][0]["text"])
    item_id = created["id"]
    assert created["title"] == "MCP Item"

    listed_res = _call_tool(client, token_a, "list_items", {"skip": 0, "limit": 10})
    assert listed_res["isError"] is False
    listed = json.loads(listed_res["content"][0]["text"])
    assert len(listed) == 1

    fetched_res = _call_tool(client, token_a, "get_item", {"item_id": item_id})
    assert fetched_res["isError"] is False
    assert json.loads(fetched_res["content"][0]["text"])["id"] == item_id

    idor_res = _call_tool(client, token_b, "get_item", {"item_id": item_id})
    assert idor_res["isError"] is True
    assert "app.internal" not in idor_res["content"][0]["text"]

    updated_res = _call_tool(
        client,
        token_a,
        "update_item",
        {"item_id": item_id, "title": "Updated", "description": "Edited", "is_completed": True},
    )
    assert updated_res["isError"] is False
    updated = json.loads(updated_res["content"][0]["text"])
    assert updated["title"] == "Updated"
    assert updated["is_completed"] is True

    deleted_res = _call_tool(client, token_a, "delete_item", {"item_id": item_id})
    assert deleted_res["isError"] is False
    assert json.loads(deleted_res["content"][0]["text"]) == {"deleted": True}


def test_mcp_client_headers_requires_token():
    with pytest.raises(PermissionError):
        mcp_headers(require_auth=True)
    assert mcp_headers(require_auth=False) == {}
