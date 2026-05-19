"""MCP Server Plugins.

This package contains all plugin implementations for the MCP server.
Each plugin provides a set of related tools.
"""

# Import plugins here for easy registration
from .atlassian import AtlassianPlugin

__all__ = [
    "AtlassianPlugin",
]


