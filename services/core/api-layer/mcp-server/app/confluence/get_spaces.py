"""Confluence Get Spaces Tool.

MCP tool for listing Confluence spaces.
"""

import logging
from typing import Any, Dict

from ..exceptions import ConfluenceError
from .client import get_confluence_client

logger = logging.getLogger("mcp-atlassian.confluence.get_spaces")


async def get_confluence_spaces() -> Dict[str, Any]:
    """Get list of accessible Confluence spaces.

    This is the main tool function that will be registered with the MCP server.

    Returns:
        Dictionary with spaces list:
        {
            "total": 5,
            "spaces": [
                {
                    "key": "MFS",
                    "id": "123456",
                    "name": "My First Space",
                    "type": "global"
                }
            ]
        }

    Raises:
        ConfluenceError: If retrieval fails
    """
    # Get Confluence client
    client = get_confluence_client()

    # Get spaces
    logger.info("Getting Confluence spaces")
    spaces = await client.get_spaces()

    logger.info(f"✅ Found {len(spaces)} spaces")

    return {"total": len(spaces), "spaces": spaces}


# Tool metadata for MCP registration
TOOL_NAME = "get_confluence_spaces"
TOOL_DESCRIPTION = "Get list of accessible Confluence spaces"
TOOL_PARAMETERS = []