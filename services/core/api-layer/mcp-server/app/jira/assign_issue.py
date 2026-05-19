"""Jira Assign Issue Tool.

MCP tool for assigning Jira issues to users.
"""

import logging
from typing import Any, Dict

from ..exceptions import JiraError, ReadOnlyModeError
from .client import get_jira_client

logger = logging.getLogger("mcp-atlassian.jira.assign_issue")


async def assign_jira_issue(
    issue_key: str,
    assignee: str,
    read_only: bool = False,
) -> Dict[str, Any]:
    """Assign a Jira issue to a user.

    This is the main tool function that will be registered with the MCP server.

    Args:
        issue_key: Issue key (e.g., "KAN-123")
        assignee: User account ID or email address
        read_only: If True, will not actually assign (dry-run)

    Returns:
        Dictionary with assignment result:
        {
            "issue_key": "KAN-123",
            "assignee": "john@example.com",
            "success": true
        }

    Raises:
        ReadOnlyModeError: If server is in read-only mode
        JiraError: If assignment fails
    """
    # Check read-only mode
    if read_only:
        logger.warning(f"Read-only mode: Would assign {issue_key} to {assignee}")
        raise ReadOnlyModeError(
            "Server is in read-only mode. Issue assignment is disabled."
        )

    # Validate inputs
    if not issue_key or not issue_key.strip():
        raise JiraError("issue_key is required")

    if not assignee or not assignee.strip():
        raise JiraError("assignee is required")

    # Get Jira client
    client = get_jira_client()

    logger.info(f"Assigning issue {issue_key} to {assignee}")

    try:
        # Prepare assignee field
        if "@" in assignee:
            # It's an email - Jira will resolve to account ID
            assignee_field = {"emailAddress": assignee.strip()}
        else:
            # Assume it's account ID
            assignee_field = {"accountId": assignee.strip()}

        # Update issue with assignee
        client.jira.update_issue_field(
            issue_key.strip().upper(), {"assignee": assignee_field}
        )

        logger.info(f"✅ Issue assigned: {issue_key} → {assignee}")

        return {
            "issue_key": issue_key.strip().upper(),
            "assignee": assignee.strip(),
            "success": True,
        }

    except Exception as e:
        logger.error(f"Failed to assign issue: {str(e)}")
        raise JiraError(f"Failed to assign issue: {str(e)}")


# Tool metadata for MCP registration
TOOL_NAME = "assign_jira_issue"
TOOL_DESCRIPTION = "Assign a Jira issue to a user (by email or account ID)"
TOOL_PARAMETERS = [
    {
        "name": "issue_key",
        "type": "string",
        "description": "Issue key (e.g., 'KAN-123')",
        "required": True,
    },
    {
        "name": "assignee",
        "type": "string",
        "description": "User email address or account ID",
        "required": True,
    },
]