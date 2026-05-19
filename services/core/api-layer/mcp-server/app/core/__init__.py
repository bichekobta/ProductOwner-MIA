"""Core MCP server components.

This package contains the core infrastructure for the plugin-based
MCP server architecture.
"""

from .plugin_base import MCPPlugin, ToolMetadata, ExternalMCPPlugin
from .registry import ToolRegistry, registry
from .router import route_tool_call, MCPCallToolRequest, MCPCallToolResponse
from .mcp_client import ExternalMCPClient

__all__ = [
    "MCPPlugin",
    "ToolMetadata",
    "ExternalMCPPlugin",
    "ToolRegistry",
    "registry",
    "route_tool_call",
    "MCPCallToolRequest",
    "MCPCallToolResponse",
    "ExternalMCPClient",
]


