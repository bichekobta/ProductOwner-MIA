"""Jira Transition Issue Tool.

MCP tool for transitioning Jira issues to different statuses.
"""

import logging
from typing import Any, Dict, Optional

from ..exceptions import JiraError, ReadOnlyModeError
from .client import get_jira_client

logger = logging.getLogger("mcp-atlassian.jira.transition_issue")


async def transition_jira_issue(
    issue_key: str,
    transition_name: str,
    comment: Optional[str] = None,
    read_only: bool = False,
) -> Dict[str, Any]:
    """Transition a Jira issue to a new status.

    This is the main tool function that will be registered with the MCP server.

    Args:
        issue_key: Issue key (e.g., "KAN-123")
        transition_name: Target status name (e.g., "In Progress", "Done", "To Do")
        comment: Optional comment to add with transition
        read_only: If True, will not actually transition (dry-run)

    Returns:
        Dictionary with transition result:
        {
            "issue_key": "KAN-123",
            "from_status": "To Do",
            "to_status": "In Progress",
            "transition_id": "21",
            "success": true
        }

    Raises:
        ReadOnlyModeError: If server is in read-only mode
        JiraError: If transition fails
    """
    # Check read-only mode
    if read_only:
        logger.warning(
            f"Read-only mode: Would transition {issue_key} to {transition_name}"
        )
        raise ReadOnlyModeError(
            "Server is in read-only mode. Issue transitions are disabled."
        )

    # Validate inputs
    if not issue_key or not issue_key.strip():
        raise JiraError("issue_key is required")

    if not transition_name or not transition_name.strip():
        raise JiraError("transition_name is required")

    # Get Jira client
    client = get_jira_client()

    logger.info(f"Transitioning issue {issue_key} to: {transition_name}")

    try:
        # Get current issue status
        issue = client.jira.issue(issue_key.strip().upper())
        from_status = issue["fields"]["status"]["name"]

        # Get available transitions (returns a list, not a dict)
        transitions = client.jira.get_issue_transitions(issue_key.strip().upper())

        # Find matching transition
        transition_id = None
        target_status = None

        for trans in transitions:
            trans_name = str(trans.get("name", ""))
            # The "to" field can be either a string, int, or dict depending on the API version
            to_field = trans.get("to", "")
            if isinstance(to_field, dict):
                to_status = str(to_field.get("name", ""))
            else:
                to_status = str(to_field)

            # Match by transition name or target status name
            if (
                trans_name.lower() == transition_name.lower()
                or to_status.lower() == transition_name.lower()
            ):
                transition_id = trans.get("id")
                target_status = to_status
                break

        if not transition_id:
            available = [t.get("name") for t in transitions]
            raise JiraError(
                f"Transition '{transition_name}' not found. Available: {', '.join(available)}"
            )

        # Prepare transition payload
        transition_data = {"transition": {"id": transition_id}}

        # Add comment if provided
        if comment:
            transition_data["update"] = {
                "comment": [
                    {
                        "add": {
                            "body": {
                                "type": "doc",
                                "version": 1,
                                "content": [
                                    {
                                        "type": "paragraph",
                                        "content": [
                                            {"type": "text", "text": comment.strip()}
                                        ],
                                    }
                                ],
                            }
                        }
                    }
                ]
            }

        # Execute transition
        # Note: set_issue_status expects status name, not transition ID
        client.jira.set_issue_status(issue_key.strip().upper(), target_status)

        logger.info(f"✅ Issue transitioned: {issue_key} → {target_status}")

        return {
            "issue_key": issue_key.strip().upper(),
            "from_status": from_status,
            "to_status": target_status,
            "transition_id": transition_id,
            "success": True,
        }

    except JiraError:
        raise
    except Exception as e:
        logger.error(f"Failed to transition issue: {str(e)}")
        raise JiraError(f"Failed to transition issue: {str(e)}")


# Tool metadata for MCP registration
TOOL_NAME = "transition_jira_issue"
TOOL_DESCRIPTION = "Transition a Jira issue to a new status (e.g., 'To Do' → 'In Progress' → 'Done')"
TOOL_PARAMETERS = [
    {
        "name": "issue_key",
        "type": "string",
        "description": "Issue key (e.g., 'KAN-123')",
        "required": True,
    },
    {
        "name": "transition_name",
        "type": "string",
        "description": "Target status name (e.g., 'In Progress', 'Done', 'To Do')",
        "required": True,
    },
    {
        "name": "comment",
        "type": "string",
        "description": "Optional comment to add with transition",
        "required": False,
    },
]