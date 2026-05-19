"""Confluence Create Space Tool.

MCP tool for creating spaces in Confluence.
"""

import asyncio
import logging
from typing import Any, Dict, Optional

from ..exceptions import ConfluenceError, ReadOnlyModeError
from .client import get_confluence_client_async

logger = logging.getLogger("mcp-atlassian.confluence.create_space")


async def create_confluence_space(
    key: str,
    name: str,
    description: Optional[str] = None,
    space_type: str = "global",
    read_only: bool = False,
    replace_if_exists: bool = True,
    project_id: Optional[str] = None,
    user_id: Optional[str] = None,
) -> Dict[str, Any]:
    """Create a space in Confluence, or replace it if it already exists.

    This is the main tool function that will be registered with the MCP server.

    Args:
        key: Space key (e.g., "TEAM", must be uppercase, no spaces)
        name: Space name (e.g., "Team Space")
        description: Space description (optional)
        space_type: Space type ("global" or "personal", default: "global")
        read_only: If True, will not actually create space (dry-run)
        replace_if_exists: If True, deletes existing space and creates new one (default: True)
        project_id: Project ID for vault credential resolution (optional)
        user_id: User ID for vault credential resolution (optional)

    Returns:
        Dictionary with created space details:
        {
            "key": "TEAM",
            "id": "123456",
            "name": "Team Space",
            "url": "https://...",
            "type": "global",
            "replaced": False  # True if space was replaced
        }

    Raises:
        ReadOnlyModeError: If server is in read-only mode
        ConfluenceError: If space creation fails
    """
    # Check read-only mode
    if read_only:
        logger.warning(f"Read-only mode: Would create space '{key}'")
        raise ReadOnlyModeError(
            "Server is in read-only mode. Space creation is disabled."
        )

    # Validate inputs
    if not key or not key.strip():
        raise ConfluenceError("key is required")

    if not name or not name.strip():
        raise ConfluenceError("name is required")

    # Validate key format (uppercase, no spaces)
    key_clean = key.strip().upper()
    if " " in key_clean:
        raise ConfluenceError("Space key cannot contain spaces")

    # Validate space_type
    if space_type not in ["global", "personal"]:
        raise ConfluenceError("space_type must be 'global' or 'personal'")

    # Get Confluence client with vault credentials if provided
    client = await get_confluence_client_async(
        project_id=project_id,
        user_id=user_id
    )

    # Check if space already exists
    existing_space = None
    space_existed = False
    
    logger.info(f"Checking if space '{key_clean}' exists...")
    try:
        existing_space = client.confluence.get_space(key_clean)
        if existing_space:
            space_existed = True
            logger.warning(f"Space '{key_clean}' already exists")
    except Exception:
        # Space doesn't exist, which is fine
        pass

    # Handle existing space
    if existing_space:
        if not replace_if_exists:
            raise ConfluenceError(
                f"Space with key '{key_clean}' already exists. "
                f"Set replace_if_exists=True to replace it."
            )
        
        logger.warning(f"🗑️ Deleting existing space '{key_clean}' to replace it...")
        try:
            client.confluence.delete_space(key_clean)
            logger.info(f"✅ Space '{key_clean}' deleted successfully")
            
            # Wait for Confluence to process the deletion
            logger.info("Waiting for Confluence to process deletion...")
            await asyncio.sleep(2)
            
        except Exception as e:
            logger.error(f"Failed to delete existing space: {e}")
            raise ConfluenceError(
                f"Cannot delete existing space '{key_clean}': {str(e)}"
            )

    logger.info(f"Creating space: {key_clean}")

    try:
        # Create space using Confluence API
        # Note: atlassian-python-api only accepts space_key and space_name
        result = client.confluence.create_space(
            key_clean,  # space_key
            name.strip(),  # space_name
        )

        # Handle case where result might be None or not a dict
        if not result:
            # Space created but no response, fetch it
            result = client.confluence.get_space(key_clean)
        
        if not result:
            raise ConfluenceError(f"Space created but unable to retrieve details")

        space_id = result.get("id")
        space_key = result.get("key", key_clean)
        space_name = result.get("name", name.strip())
        space_url = f"{client.url}/spaces/{space_key}"

        if space_existed:
            logger.info(f"✅ Space replaced: {space_key}")
        else:
            logger.info(f"✅ Space created: {space_key}")

        # Update description separately if provided
        if description:
            try:
                update_data = {
                    "name": space_name,
                    "description": {
                        "plain": {
                            "value": description.strip(),
                            "representation": "plain",
                        }
                    },
                }
                client.confluence.update_space(space_key, update_data)
                logger.info(f"✅ Space description updated: {space_key}")
            except Exception as e:
                logger.warning(f"Failed to update space description: {str(e)}")

        return {
            "key": space_key,
            "id": space_id,
            "name": space_name,
            "url": space_url,
            "type": space_type,
            "replaced": space_existed,
        }

    except Exception as e:
        error_msg = str(e)
        if "already exists" in error_msg.lower():
            # This should not happen anymore since we check and delete first
            # But keep for safety
            raise ConfluenceError(
                f"Space with key '{key_clean}' already exists. "
                f"This is unexpected - the space might have been recreated after deletion check."
            )
        logger.error(f"Failed to create space: {error_msg}")
        raise ConfluenceError(f"Failed to create space: {error_msg}")


# Tool metadata for MCP registration
TOOL_NAME = "create_confluence_space"
TOOL_DESCRIPTION = "Create a new space in Confluence, or replace it if it already exists (requires admin permissions)"
TOOL_PARAMETERS = [
    {
        "name": "key",
        "type": "string",
        "description": "Space key (e.g., 'TEAM', must be uppercase, no spaces)",
        "required": True,
    },
    {
        "name": "name",
        "type": "string",
        "description": "Space name (e.g., 'Team Space')",
        "required": True,
    },
    {
        "name": "description",
        "type": "string",
        "description": "Space description (optional)",
        "required": False,
    },
    {
        "name": "space_type",
        "type": "string",
        "description": "Space type: 'global' or 'personal' (default: 'global')",
        "required": False,
    },
    {
        "name": "replace_if_exists",
        "type": "boolean",
        "description": "If True, replaces existing space by deleting and recreating it (default: True)",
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