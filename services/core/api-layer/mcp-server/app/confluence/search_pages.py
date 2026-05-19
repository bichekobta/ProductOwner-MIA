"""Confluence Search Pages Tool.

MCP tool for searching Confluence pages using CQL.
"""

import logging
from typing import Any, Dict, Optional

from ..exceptions import ConfluenceError
from .client import get_confluence_client_async

logger = logging.getLogger("mcp-atlassian.confluence.search_pages")


async def search_confluence_pages(
    query: str,
    space_key: Optional[str] = None,
    max_results: int = 25,
    project_id: Optional[str] = None,
    user_id: Optional[str] = None,
) -> Dict[str, Any]:
    """Search Confluence pages using CQL.

    This is the main tool function that will be registered with the MCP server.

    Args:
        query: Search query (text or CQL)
        space_key: Filter by space key (optional)
        max_results: Maximum results to return (default: 25, max: 100)
        project_id: Project ID for vault credential resolution (optional)
        user_id: User ID for vault credential resolution (optional)

    Returns:
        Dictionary with search results:
        {
            "total": 10,
            "pages": [
                {
                    "id": "123456",
                    "title": "Page title",
                    "url": "https://...",
                    "space_key": "MFS",
                    "excerpt": "Page excerpt..."
                }
            ],
            "query": "original query"
        }

    Raises:
        ConfluenceError: If search fails
    """
    # Validate inputs
    if not query or not query.strip():
        raise ConfluenceError("query is required")

    # Get Confluence client with project-specific credentials if provided
    client = await get_confluence_client_async(project_id=project_id, user_id=user_id, use_vault=True)

    # Search pages
    logger.info(f"Searching Confluence: {query}")
    result = await client.search_pages(
        query=query.strip(),
        space_key=space_key.strip().upper() if space_key else None,
        max_results=max_results,
    )

    logger.info(f"✅ Search completed: {result['total']} pages found")

    return result


# Tool metadata for MCP registration
TOOL_NAME = "search_confluence_pages"
TOOL_DESCRIPTION = "Search Confluence pages using CQL (Confluence Query Language)"
TOOL_PARAMETERS = [
    {
        "name": "query",
        "type": "string",
        "description": "Search query (text or CQL)",
        "required": True,
    },
    {
        "name": "space_key",
        "type": "string",
        "description": "Filter by space key (optional)",
        "required": False,
    },
    {
        "name": "max_results",
        "type": "number",
        "description": "Maximum results to return (default: 25, max: 100)",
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