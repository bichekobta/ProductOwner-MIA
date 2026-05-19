"""Confluence Update Space Tool.

MCP tool for updating Confluence spaces.
"""

import logging
from typing import Any, Dict, Optional

from ..exceptions import ConfluenceError, ReadOnlyModeError
from .client import get_confluence_client

logger = logging.getLogger("mcp-atlassian.confluence.update_space")


async def update_confluence_space(
    key: str,
    name: Optional[str] = None,
    description: Optional[str] = None,
    read_only: bool = False,
) -> Dict[str, Any]:
    """Update a Confluence space.

    This is the main tool function that will be registered with the MCP server.

    Args:
        key: Space key to update (e.g., "TEAM")
        name: New space name (optional)
        description: New space description (optional)
        read_only: If True, will not actually update (dry-run)

    Returns:
        Dictionary with updated space details:
        {
            "key": "TEAM",
            "id": "123456",
            "name": "Updated Team Space",
            "url": "https://...",
            "success": true
        }

    Raises:
        ReadOnlyModeError: If server is in read-only mode
        ConfluenceError: If update fails
    """
    # Check read-only mode
    if read_only:
        logger.warning(f"Read-only mode: Would update space '{key}'")
        raise ReadOnlyModeError(
            "Server is in read-only mode. Space updates are disabled."
        )

    # Validate inputs
    if not key or not key.strip():
        raise ConfluenceError("key is required")

    # Check that at least one field is being updated
    if not name and not description:
        raise ConfluenceError("At least one of 'name' or 'description' must be provided")

    # Get Confluence client
    client = get_confluence_client()

    key_clean = key.strip().upper()
    logger.info(f"Updating space: {key_clean}")

    try:
        # Get current space info
        space = client.confluence.get_space(key_clean)

        if not space:
            raise ConfluenceError(f"Space '{key_clean}' not found")

        # Prepare update data
        update_data = {
            "name": name.strip() if name else space.get("name"),
            "description": {
                "plain": {
                    "value": description.strip() if description else space.get("description", {}).get("plain", {}).get("value", ""),
                    "representation": "plain",
                }
            },
        }

        # Update space
        result = client.confluence.update_space(key_clean, update_data)

        logger.info(f"✅ Space updated: {key_clean}")

        return {
            "key": result.get("key"),
            "id": result.get("id"),
            "name": result.get("name"),
            "url": f"{client.url}/spaces/{key_clean}",
            "success": True,
        }

    except ConfluenceError:
        raise
    except Exception as e:
        logger.error(f"Failed to update space: {str(e)}")
        raise ConfluenceError(f"Failed to update space: {str(e)}")


# Tool metadata for MCP registration
TOOL_NAME = "update_confluence_space"
TOOL_DESCRIPTION = "Update a Confluence space (name and/or description)"
TOOL_PARAMETERS = [
    {
        "name": "key",
        "type": "string",
        "description": "Space key to update (e.g., 'TEAM')",
        "required": True,
    },
    {
        "name": "name",
        "type": "string",
        "description": "New space name (optional)",
        "required": False,
    },
    {
        "name": "description",
        "type": "string",
        "description": "New space description (optional)",
        "required": False,
    },
]