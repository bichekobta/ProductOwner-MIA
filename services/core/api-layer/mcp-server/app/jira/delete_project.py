"""Jira Delete Project Tool.

MCP tool for deleting Jira projects.
"""

import logging
from typing import Any, Dict

from ..exceptions import JiraError, ReadOnlyModeError
from .client import get_jira_client_async

logger = logging.getLogger("mcp-atlassian.jira.delete_project")


async def delete_jira_project(
    key: str,
    read_only: bool = False,
) -> Dict[str, Any]:
    """Delete a Jira project.

    This is the main tool function that will be registered with the MCP server.

    WARNING: This operation is irreversible and will delete all issues, 
    boards, sprints, and configurations in the project.
    
    NOTE: In Jira Cloud, deleted projects go to a recycle bin for 30 days before
    automatic deletion. The project key will be reserved for 30 days. This is a 
    Jira Cloud platform limitation (unlike Confluence which deletes immediately).

    Args:
        key: Project key to delete (e.g., "PROJ")
        read_only: If True, will not actually delete (dry-run)

    Returns:
        Dictionary with deletion result:
        {
            "key": "PROJ",
            "deleted": true,
            "message": "Project PROJ deleted successfully"
        }

    Raises:
        ReadOnlyModeError: If server is in read-only mode
        JiraError: If deletion fails
    """
    # Check read-only mode
    if read_only:
        logger.warning(f"Read-only mode: Would delete project '{key}'")
        raise ReadOnlyModeError(
            "Server is in read-only mode. Project deletion is disabled."
        )

    # Validate inputs
    if not key or not key.strip():
        raise JiraError("key is required")

    # Get Jira client
    client = await get_jira_client_async()

    key_clean = key.strip().upper()
    logger.warning(f"⚠️  DELETING PROJECT: {key_clean} (irreversible operation)")

    try:
        # Verify project exists first
        project = await client.get_project_by_key(key_clean)

        if not project:
            raise JiraError(f"Project '{key_clean}' not found")

        project_name = project.get("name")
        project_id = project.get("id")

        # Delete project via Jira v2 API
        # v2 API: DELETE /rest/api/2/project/{projectKey} → Sends to recycle bin
        # v3 API: DELETE /rest/api/3/projects/{projectIdOrKey} → Returns 404 in Cloud
        try:
            import httpx
            import base64
            
            # Build the delete URL using v2 API
            base_url = client.url.rstrip("/")
            delete_url = f"{base_url}/rest/api/2/project/{key_clean}"
            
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
            # v2 API returns 204 No Content on success (project goes to recycle bin)
            if response.status_code in [200, 202, 204]:
                logger.info(f"✅ Project deleted: {key_clean}")
                logger.info(f"ℹ️  Project will be permanently deleted from Jira recycle bin in 30 days (Jira Cloud limitation)")
                
                return {
                    "key": key_clean,
                    "id": project_id,
                    "name": project_name,
                    "deleted": True,
                    "message": f"Project '{key_clean}' ({project_name}) deleted successfully",
                    "note": "Project is in Jira recycle bin and will be permanently deleted in 30 days",
                }
            elif response.status_code == 401:
                raise JiraError(f"Authentication failed when deleting project {key_clean}")
            elif response.status_code == 403:
                raise JiraError(f"Permission denied: Cannot delete project {key_clean}")
            elif response.status_code == 404:
                raise JiraError(f"Project '{key_clean}' not found during deletion")
            else:
                error_msg = response.text or f"HTTP {response.status_code}"
                raise JiraError(f"Failed to delete project {key_clean}: {error_msg}")
        
        except Exception as e:
            if isinstance(e, JiraError):
                raise
            logger.error(f"Failed to delete project: {str(e)}")
            raise JiraError(f"Failed to delete project {key_clean}: {str(e)}")

    except JiraError:
        raise
    except Exception as e:
        logger.error(f"Failed to delete project: {str(e)}")
        raise JiraError(f"Failed to delete project {key_clean}: {str(e)}")


# Tool metadata for MCP registration
TOOL_NAME = "delete_jira_project"
TOOL_DESCRIPTION = "Delete a Jira project (WARNING: irreversible, deletes all issues and configurations)"
TOOL_PARAMETERS = [
    {
        "name": "key",
        "type": "string",
        "description": "Project key to delete (e.g., 'PROJ')",
        "required": True,
    },
]
