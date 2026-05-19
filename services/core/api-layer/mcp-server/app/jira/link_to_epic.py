"""Jira Link to Epic Tool.

MCP tool for linking issues to Epics.
"""

import logging
from typing import Any, Dict

from ..exceptions import JiraError, ReadOnlyModeError
from .client import get_jira_client

logger = logging.getLogger("mcp-atlassian.jira.link_to_epic")


async def link_jira_issue_to_epic(
    issue_key: str,
    epic_key: str,
    read_only: bool = False,
) -> Dict[str, Any]:
    """Link a Jira issue to an Epic.

    This is the main tool function that will be registered with the MCP server.

    Args:
        issue_key: Issue key to link (e.g., "KAN-123")
        epic_key: Epic key to link to (e.g., "KAN-5")
        read_only: If True, will not actually link (dry-run)

    Returns:
        Dictionary with link result:
        {
            "issue_key": "KAN-123",
            "epic_key": "KAN-5",
            "success": true
        }

    Raises:
        ReadOnlyModeError: If server is in read-only mode
        JiraError: If linking fails
    """
    # Check read-only mode
    if read_only:
        logger.warning(f"Read-only mode: Would link {issue_key} to Epic {epic_key}")
        raise ReadOnlyModeError(
            "Server is in read-only mode. Issue linking is disabled."
        )

    # Validate inputs
    if not issue_key or not issue_key.strip():
        raise JiraError("issue_key is required")

    if not epic_key or not epic_key.strip():
        raise JiraError("epic_key is required")

    # Get Jira client
    client = get_jira_client()

    issue_key_clean = issue_key.strip().upper()
    epic_key_clean = epic_key.strip().upper()

    logger.info(f"Linking issue {issue_key_clean} to Epic {epic_key_clean}")

    try:
        # Update issue with parent field
        client.jira.update_issue_field(
            issue_key_clean, {"parent": {"key": epic_key_clean}}
        )

        logger.info(f"✅ Issue linked: {issue_key_clean} → {epic_key_clean}")

        return {
            "issue_key": issue_key_clean,
            "epic_key": epic_key_clean,
            "success": True,
        }

    except Exception as e:
        logger.error(f"Failed to link issue to epic: {str(e)}")
        raise JiraError(f"Failed to link issue to epic: {str(e)}")


# Tool metadata for MCP registration
TOOL_NAME = "link_jira_issue_to_epic"
TOOL_DESCRIPTION = "Link a Jira issue to an Epic (set parent relationship)"
TOOL_PARAMETERS = [
    {
        "name": "issue_key",
        "type": "string",
        "description": "Issue key to link (e.g., 'KAN-123')",
        "required": True,
    },
    {
        "name": "epic_key",
        "type": "string",
        "description": "Epic key to link to (e.g., 'KAN-5')",
        "required": True,
    },
]