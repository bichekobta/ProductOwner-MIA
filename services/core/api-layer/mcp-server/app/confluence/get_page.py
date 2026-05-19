"""Confluence Get Page Tool.

MCP tool for getting Confluence page details.
"""

import logging
from typing import Any, Dict

from ..exceptions import ConfluenceError, ConfluenceNotFoundError
from .client import get_confluence_client

logger = logging.getLogger("mcp-atlassian.confluence.get_page")


async def get_confluence_page(
    page_id: str,
    include_content: bool = True,
) -> Dict[str, Any]:
    """Get a Confluence page by ID.

    This is the main tool function that will be registered with the MCP server.

    Args:
        page_id: Page ID
        include_content: Whether to include page content (default: True)

    Returns:
        Dictionary with page details:
        {
            "id": "123456",
            "title": "Page title",
            "content": "Page content (markdown)",
            "content_html": "Page content (HTML)",
            "url": "https://...",
            "space_key": "MFS",
            "version": 1
        }

    Raises:
        ConfluenceNotFoundError: If page not found
        ConfluenceError: If retrieval fails
    """
    # Validate inputs
    if not page_id or not page_id.strip():
        raise ConfluenceError("page_id is required")

    # Get Confluence client
    client = get_confluence_client()

    # Get page
    logger.info(f"Getting page: {page_id}")
    result = await client.get_page(page_id.strip(), include_content=include_content)

    logger.info(f"✅ Page retrieved: {page_id}")

    return result


# Tool metadata for MCP registration
TOOL_NAME = "get_confluence_page"
TOOL_DESCRIPTION = "Get a Confluence page by ID (returns content in Markdown and HTML)"
TOOL_PARAMETERS = [
    {
        "name": "page_id",
        "type": "string",
        "description": "Page ID",
        "required": True,
    },
    {
        "name": "include_content",
        "type": "boolean",
        "description": "Whether to include page content (default: true)",
        "required": False,
    },
]