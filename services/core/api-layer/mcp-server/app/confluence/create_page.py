"""Confluence Create Page Tool.

MCP tool for creating pages in Confluence.
"""

import logging
from typing import Any, Dict, Optional

from ..exceptions import ConfluenceError, ReadOnlyModeError
from .client import get_confluence_client_async

logger = logging.getLogger("mcp-atlassian.confluence.create_page")


async def create_confluence_page(
    space_key: str,
    title: str,
    content: str,
    parent_id: Optional[str] = None,
    content_format: str = "markdown",
    read_only: bool = False,
    project_id: Optional[str] = None,
    user_id: Optional[str] = None,
) -> Dict[str, Any]:
    """Create a page in Confluence.

    This is the main tool function that will be registered with the MCP server.

    Args:
        space_key: Confluence space key (e.g., "MFS")
        title: Page title
        content: Page content (markdown or HTML)
        parent_id: Parent page ID (optional, for creating child pages)
        content_format: Content format ("markdown" or "html", default: "markdown")
        read_only: If True, will not actually create page (dry-run)
        project_id: Project ID for vault credential resolution (optional)
        user_id: User ID for vault credential resolution (optional)

    Returns:
        Dictionary with created page details:
        {
            "id": "123456",
            "title": "Page title",
            "url": "https://...",
            "space_key": "MFS"
        }

    Raises:
        ReadOnlyModeError: If server is in read-only mode
        ConfluenceError: If page creation fails
    """
    # Check read-only mode
    if read_only:
        logger.warning(f"Read-only mode: Would create page '{title}' in {space_key}")
        raise ReadOnlyModeError(
            "Server is in read-only mode. Page creation is disabled."
        )

    # Validate inputs
    if not space_key or not space_key.strip():
        raise ConfluenceError("space_key is required")

    if not title or not title.strip():
        raise ConfluenceError("title is required")

    if not content or not content.strip():
        raise ConfluenceError("content is required")

    # Get Confluence client with vault credentials if provided
    client = await get_confluence_client_async(
        project_id=project_id,
        user_id=user_id
    )

    # Create page
    result = await client.create_page(
        space_key=space_key.strip().upper(),
        title=title.strip(),
        content=content.strip(),
        parent_id=parent_id,
        content_format=content_format,
    )

    logger.info(f"✅ Page created successfully: {result['id']}")

    return result


# Tool metadata for MCP registration
TOOL_NAME = "create_confluence_page"
TOOL_DESCRIPTION = "Create a page in Confluence (supports Markdown or HTML)"
TOOL_PARAMETERS = [
    {
        "name": "space_key",
        "type": "string",
        "description": "Confluence space key (e.g., 'MFS')",
        "required": True,
    },
    {
        "name": "title",
        "type": "string",
        "description": "Page title",
        "required": True,
    },
    {
        "name": "content",
        "type": "string",
        "description": "Page content (Markdown or HTML)",
        "required": True,
    },
    {
        "name": "parent_id",
        "type": "string",
        "description": "Parent page ID for creating child pages (optional)",
        "required": False,
    },
    {
        "name": "content_format",
        "type": "string",
        "description": "Content format: 'markdown' or 'html' (default: 'markdown')",
        "required": False,
    },
    {
        "name": "project_id",
        "type": "string",
        "description": "Project ID for vault credential resolution (optional)",
        "required": False,
    },
    {
        "name": "user_id",
        "type": "string",
        "description": "User ID for vault credential resolution (optional)",
        "required": False,
    },
]