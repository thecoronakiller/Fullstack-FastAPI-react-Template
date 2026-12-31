"""Shared MCP server instance — created before tool modules register."""
from mcp.server.mcpserver import MCPServer

mcp = MCPServer("Fullstack Template MCP Server")
