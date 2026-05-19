"""Confluence Update Page Tool.

MCP tool for updating Confluence pages.
"""

import logging
from typing import Any, Dict, Optional

from ..exceptions import ConfluenceError, ReadOnlyModeError
from .client import get_confluence_client

logger = logging.getLogger("mcp-atlassian.confluence.update_page")


async def update_confluence_page(
    page_id: str,
    title: Optional[str] = None,
    content: Optional[str] = None,
    content_format: str = "markdown",
    read_only: bool = False,
) -> Dict[str, Any]:
    """Update a Confluence page.

    This is the main tool function that will be registered with the MCP server.

    Args:
        page_id: Page ID to update
        title: New title (optional)
        content: New content (optional)
        content_format: Content format ("markdown" or "html", default: "markdown")
        read_only: If True, will not actually update (dry-run)

    Returns:
        Dictionary with updated page details:
        {
            "id": "123456",
            "title": "Updated title",
            "url": "https://...",
            "version": 2
        }

    Raises:
        ReadOnlyModeError: If server is in read-only mode
        ConfluenceError: If update fails
    """
    # Check read-only mode
    if read_only:
        logger.warning(f"Read-only mode: Would update page {page_id}")
        raise ReadOnlyModeError(
            "Server is in read-only mode. Page updates are disabled."
        )

    # Validate inputs
    if not page_id or not page_id.strip():
        raise ConfluenceError("page_id is required")

    # Check that at least one field is being updated
    if not title and not content:
        raise ConfluenceError("At least one of 'title' or 'content' must be provided")

    # Get Confluence client
    client = get_confluence_client()

    # Update page
    logger.info(f"Updating page: {page_id}")
    result = await client.update_page(
        page_id=page_id.strip(),
        title=title.strip() if title else None,
        content=content.strip() if content else None,
        content_format=content_format,
    )

    logger.info(f"✅ Page updated successfully: {page_id}")

    return result


# Tool metadata for MCP registration
TOOL_NAME = "update_confluence_page"
TOOL_DESCRIPTION = "Update a Confluence page (title and/or content)"
TOOL_PARAMETERS = [
    {
        "name": "page_id",
        "type": "string",
        "description": "Page ID to update",
        "required": True,
    },
    {
        "name": "title",
        "type": "string",
        "description": "New title (optional)",
        "required": False,
    },
    {
        "name": "content",
        "type": "string",
        "description": "New content (optional)",
        "required": False,
    },
    {
        "name": "content_format",
        "type": "string",
        "description": "Content format: 'markdown' or 'html' (default: 'markdown')",
        "required": False,
    },
]