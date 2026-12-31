"""Mount FastAPI's built-in MCP server onto the FastAPI application."""
from __future__ import annotations

from typing import TYPE_CHECKING

from src.mcp._client import set_app
from src.mcp.auth import JwtTokenVerifier
from src.mcp.tools.items import register_item_tools

if TYPE_CHECKING:
    from fastapi import FastAPI
    from fastmcp import FastMCP


def mount_mcp(app: FastAPI, path: str = "/mcp") -> FastMCP:
    """Mount the authenticated Streamable HTTP MCP server at the given path."""
    set_app(app)
    server = app.mcp(path=path, auth=JwtTokenVerifier())
    register_item_tools(server)
    return server
