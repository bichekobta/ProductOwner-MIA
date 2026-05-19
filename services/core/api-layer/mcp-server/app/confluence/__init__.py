"""Confluence tools for MCP Atlassian Server."""

from . import (
    add_comment,
    create_page,
    create_space,
    delete_space,
    get_page,
    get_spaces,
    search_pages,
    update_page,
    update_space,
)
from .client import ConfluenceClient, get_confluence_client, get_confluence_client_async

__all__ = [
    "ConfluenceClient",
    "get_confluence_client",
    "get_confluence_client_async",
    "create_page",
    "get_page",
    "search_pages",
    "update_page",
    "get_spaces",
    "create_space",
    "update_space",
    "delete_space",
    "add_comment",
]