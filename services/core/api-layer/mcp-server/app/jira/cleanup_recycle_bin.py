"""Jira Cleanup Recycle Bin Tool.

MCP tool for permanently deleting projects from Jira recycle bin.
This allows project keys to be reused after deletion.
"""

import base64
import logging
from typing import Any, Dict

import httpx

from ..exceptions import JiraError, ReadOnlyModeError
from .client import get_jira_client_async

logger = logging.getLogger("mcp-atlassian.jira.cleanup_recycle_bin")


async def cleanup_jira_recycle_bin(
    key: str,
    read_only: bool = False,
) -> Dict[str, Any]:
    """Permanently delete a project from Jira recycle bin.

    This allows the project key to be reused. Only works on soft-deleted projects.

    Args:
        key: Project key to permanently delete (e.g., "PROJ")
        read_only: If True, will not actually delete (dry-run)

    Returns:
        Dictionary with cleanup result:
        {
            "key": "PROJ",
            "permanently_deleted": true,
            "message": "Project PROJ permanently deleted from recycle bin"
        }

    Raises:
        ReadOnlyModeError: If server is in read-only mode
        JiraError: If cleanup fails
    """
    # Check read-only mode
    if read_only:
        logger.warning(f"Read-only mode: Would permanently delete '{key}' from recycle bin")
        raise ReadOnlyModeError(
            "Server is in read-only mode. Recycle bin cleanup is disabled."
        )

    # Validate inputs
    if not key or not key.strip():
        raise JiraError("Project key cannot be empty")

    key_clean = key.strip().upper()
    logger.info(f"Cleaning up project '{key_clean}' from Jira recycle bin...")

    try:
        # Get authenticated client
        client = await get_jira_client_async()
        
        # First, list deleted projects to find the ID
        logger.debug(f"Listing deleted projects...")
        list_url = f"{client.url}/rest/api/3/projects"
        
        # Prepare headers with auth
        headers = {"Accept": "application/json", "Content-Type": "application/json"}
        if isinstance(client.auth, tuple):
            username, token = client.auth
            credentials = base64.b64encode(f"{username}:{token}".encode()).decode()
            headers["Authorization"] = f"Basic {credentials}"
        
        async with httpx.AsyncClient(timeout=30.0, headers=headers) as http_client:
            # Get deleted projects
            response = await http_client.get(
                list_url,
                params={"status": "DELETED"}
            )
            
            if response.status_code != 200:
                raise JiraError(
                    f"Failed to list deleted projects: {response.status_code} - {response.text}"
                )
            
            deleted_projects = response.json()
            logger.debug(f"Found {len(deleted_projects)} deleted projects")
            
            # Find the project by key
            project_id = None
            project_name = None
            for proj in deleted_projects:
                if proj.get("key") == key_clean:
                    project_id = proj.get("id")
                    project_name = proj.get("name")
                    logger.info(f"Found deleted project: {key_clean} (ID: {project_id}, Name: {project_name})")
                    break
            
            if not project_id:
                raise JiraError(
                    f"Project '{key_clean}' not found in recycle bin. It may have already been permanently deleted."
                )
            
            # Now permanently delete it
            delete_url = f"{client.url}/rest/api/3/projects/{project_id}"
            logger.info(f"Permanently deleting project {project_id} from recycle bin...")
            
            delete_response = await http_client.delete(delete_url)
            
            # Jira returns 200, 202, or 204 for successful deletion
            if delete_response.status_code not in [200, 202, 204]:
                error_msg = delete_response.text or f"HTTP {delete_response.status_code}"
                logger.error(f"Deletion failed: {error_msg}")
                raise JiraError(
                    f"Failed to permanently delete project from recycle bin: {error_msg}"
                )
            
            logger.info(f"✅ Project '{key_clean}' permanently deleted from recycle bin")
            
            return {
                "key": key_clean,
                "id": project_id,
                "name": project_name,
                "permanently_deleted": True,
                "success": True,
                "message": f"Project '{key_clean}' ({project_name}) permanently deleted from recycle bin. Key '{key_clean}' can now be reused.",
            }

    except JiraError:
        raise
    except httpx.HTTPError as e:
        logger.error(f"HTTP error: {e}")
        raise JiraError(f"Failed to cleanup recycle bin: {str(e)}")
    except Exception as e:
        logger.error(f"Unexpected error: {e}", exc_info=True)
        raise JiraError(f"Unexpected error: {str(e)}")


# Tool metadata for MCP registration
TOOL_NAME = "cleanup_jira_recycle_bin"
TOOL_DESCRIPTION = "Permanently delete a project from Jira recycle bin to allow key reuse"
TOOL_PARAMETERS = [
    {
        "name": "key",
        "type": "string",
        "description": "Project key to permanently delete from recycle bin (e.g., 'PROJ')",
        "required": True,
    },
]
