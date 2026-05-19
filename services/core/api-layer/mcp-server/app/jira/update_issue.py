"""Jira Update Issue Tool.

MCP tool for updating Jira issues.
"""

import logging
from typing import Any, Dict, List, Optional

from ..exceptions import JiraError, ReadOnlyModeError
from .client import get_jira_client

logger = logging.getLogger("mcp-atlassian.jira.update_issue")


async def update_jira_issue(
    issue_key: str,
    summary: Optional[str] = None,
    description: Optional[str] = None,
    labels: Optional[List[str]] = None,
    assignee: Optional[str] = None,
    priority: Optional[str] = None,
    read_only: bool = False,
) -> Dict[str, Any]:
    """Update a Jira issue.

    This is the main tool function that will be registered with the MCP server.

    Args:
        issue_key: Issue key to update (e.g., "KAN-123")
        summary: New summary/title (optional)
        description: New description (optional)
        labels: New labels (replaces existing, optional)
        assignee: Assignee account ID or email (optional)
        priority: New priority name (optional)
        read_only: If True, will not actually update (dry-run)

    Returns:
        Dictionary with updated issue details

    Raises:
        ReadOnlyModeError: If server is in read-only mode
        JiraError: If update fails
    """
    # Check read-only mode
    if read_only:
        logger.warning(f"Read-only mode: Would update issue {issue_key}")
        raise ReadOnlyModeError(
            "Server is in read-only mode. Issue updates are disabled."
        )

    # Validate inputs
    if not issue_key or not issue_key.strip():
        raise JiraError("issue_key is required")

    # Check that at least one field is being updated
    if not any([summary, description, labels, assignee, priority]):
        raise JiraError("At least one field must be provided for update")

    # Get Jira client
    client = get_jira_client()

    # Build update fields
    fields = {}

    if summary:
        fields["summary"] = summary.strip()

    if description is not None:
        fields["description"] = client._format_description_adf(description.strip())

    if labels is not None:
        fields["labels"] = labels

    if assignee:
        # Try to find user by email or account ID
        if "@" in assignee:
            # It's an email, need to find account ID
            # For now, just use as-is (Jira API will handle)
            fields["assignee"] = {"emailAddress": assignee}
        else:
            # Assume it's account ID
            fields["assignee"] = {"accountId": assignee}

    if priority:
        fields["priority"] = {"name": priority}

    # Update issue
    logger.info(f"Updating issue: {issue_key} with fields: {list(fields.keys())}")

    try:
        client.jira.update_issue_field(issue_key.strip().upper(), fields)
        logger.info(f"✅ Issue updated: {issue_key}")

        # Get updated issue to return
        result = await client.get_issue(issue_key.strip().upper())
        return result

    except Exception as e:
        logger.error(f"Failed to update issue: {str(e)}")
        raise JiraError(f"Failed to update issue: {str(e)}")


# Tool metadata for MCP registration
TOOL_NAME = "update_jira_issue"
TOOL_DESCRIPTION = "Update a Jira issue (summary, description, labels, assignee, priority)"
TOOL_PARAMETERS = [
    {
        "name": "issue_key",
        "type": "string",
        "description": "Issue key to update (e.g., 'KAN-123')",
        "required": True,
    },
    {
        "name": "summary",
        "type": "string",
        "description": "New summary/title (optional)",
        "required": False,
    },
    {
        "name": "description",
        "type": "string",
        "description": "New description (optional)",
        "required": False,
    },
    {
        "name": "labels",
        "type": "array",
        "description": "New labels - replaces existing (optional)",
        "required": False,
    },
    {
        "name": "assignee",
        "type": "string",
        "description": "Assignee account ID or email (optional)",
        "required": False,
    },
    {
        "name": "priority",
        "type": "string",
        "description": "New priority name (e.g., 'High', 'Medium', 'Low')",
        "required": False,
    },
]