"""Confluence Delete Space Tool.

MCP tool for deleting Confluence spaces.
"""

import logging
from typing import Any, Dict
import httpx

from ..exceptions import ConfluenceError, ReadOnlyModeError
from .client import get_confluence_client_async

logger = logging.getLogger("mcp-atlassian.confluence.delete_space")


async def delete_confluence_space(
    key: str,
    read_only: bool = False,
) -> Dict[str, Any]:
    """Delete a Confluence space.

    This is the main tool function that will be registered with the MCP server.

    WARNING: This operation is irreversible and will delete all pages in the space.

    Args:
        key: Space key to delete (e.g., "TEAM")
        read_only: If True, will not actually delete (dry-run)

    Returns:
        Dictionary with deletion result:
        {
            "key": "TEAM",
            "deleted": true,
            "message": "Space TEAM deleted successfully"
        }

    Raises:
        ReadOnlyModeError: If server is in read-only mode
        ConfluenceError: If deletion fails
    """
    # Check read-only mode
    if read_only:
        logger.warning(f"Read-only mode: Would delete space '{key}'")
        raise ReadOnlyModeError(
            "Server is in read-only mode. Space deletion is disabled."
        )

    # Validate inputs
    if not key or not key.strip():
        raise ConfluenceError("key is required")

    # Get Confluence client
    client = await get_confluence_client_async()

    key_clean = key.strip().upper()
    logger.warning(f"⚠️  DELETING SPACE: {key_clean} (irreversible operation)")

    try:
        # Verify space exists first
        try:
            space = client.confluence.get_space(key_clean)
            if not space:
                raise ConfluenceError(f"Space '{key_clean}' not found")
            space_name = space.get("name")
        except Exception as e:
            raise ConfluenceError(f"Space '{key_clean}' not found or inaccessible: {str(e)}")

        # Delete space via REST API v2
        # Build the delete URL - use the space key to delete via REST API
        import base64
        
        base_url = client.url.rstrip("/")
        delete_url = f"{base_url}/rest/api/space/{key_clean}"
        
        # Prepare authentication headers
        headers = {
            "Accept": "application/json",
            "Content-Type": "application/json",
        }
        
        # Add proper HTTP Basic Auth header for httpx
        if isinstance(client.auth, tuple):
            username, token = client.auth
            # Create Basic Auth header
            credentials = base64.b64encode(f"{username}:{token}".encode()).decode()
            headers["Authorization"] = f"Basic {credentials}"
        
        # Make the DELETE request
        logger.debug(f"DELETE {delete_url}")
        async with httpx.AsyncClient(timeout=30.0, headers=headers) as http_client:
            response = await http_client.delete(delete_url)
            logger.debug(f"Response status: {response.status_code}")
        
        # Check response status
        # Confluence v2 API returns 202 Accepted for async deletion
        if response.status_code in [200, 202, 204]:
            logger.info(f"✅ Space deleted: {key_clean}")
            return {
                "key": key_clean,
                "name": space_name,
                "deleted": True,
                "message": f"Space '{key_clean}' ({space_name}) deleted successfully",
            }
        elif response.status_code == 401:
            raise ConfluenceError(f"Authentication failed when deleting space {key_clean}")
        elif response.status_code == 403:
            raise ConfluenceError(f"Permission denied: Cannot delete space {key_clean}")
        elif response.status_code == 404:
            raise ConfluenceError(f"Space '{key_clean}' not found")
        else:
            error_msg = response.text or f"HTTP {response.status_code}"
            raise ConfluenceError(f"Failed to delete space {key_clean}: {error_msg}")

    except ConfluenceError:
        raise
    except Exception as e:
        logger.error(f"Failed to delete space: {str(e)}")
        raise ConfluenceError(f"Failed to delete space: {str(e)}")


# Tool metadata for MCP registration
TOOL_NAME = "delete_confluence_space"
TOOL_DESCRIPTION = "Delete a Confluence space (WARNING: irreversible, deletes all pages)"
TOOL_PARAMETERS = [
    {
        "name": "key",
        "type": "string",
        "description": "Space key to delete (e.g., 'TEAM')",
        "required": True,
    },
]