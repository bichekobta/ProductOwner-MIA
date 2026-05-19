"""Jira Add Comment Tool.

MCP tool for adding comments to Jira issues.
"""

import logging
from typing import Any, Dict

from ..exceptions import JiraError, ReadOnlyModeError
from .client import get_jira_client

logger = logging.getLogger("mcp-atlassian.jira.add_comment")


async def add_jira_comment(
    issue_key: str,
    comment: str,
    read_only: bool = False,
) -> Dict[str, Any]:
    """Add a comment to a Jira issue.

    This is the main tool function that will be registered with the MCP server.

    Args:
        issue_key: Issue key (e.g., "KAN-123")
        comment: Comment text to add
        read_only: If True, will not actually add comment (dry-run)

    Returns:
        Dictionary with comment details:
        {
            "comment_id": "10001",
            "issue_key": "KAN-123",
            "author": "John Doe",
            "body": "Comment text",
            "created": "2025-10-05T10:00:00Z"
        }

    Raises:
        ReadOnlyModeError: If server is in read-only mode
        JiraError: If comment addition fails
    """
    # Check read-only mode
    if read_only:
        logger.warning(f"Read-only mode: Would add comment to {issue_key}")
        raise ReadOnlyModeError(
            "Server is in read-only mode. Adding comments is disabled."
        )

    # Validate inputs
    if not issue_key or not issue_key.strip():
        raise JiraError("issue_key is required")

    if not comment or not comment.strip():
        raise JiraError("comment text is required")

    # Get Jira client
    client = get_jira_client()

    logger.info(f"Adding comment to issue: {issue_key}")

    try:
        # Add comment (plain text)
        result = client.jira.issue_add_comment(
            issue_key.strip().upper(), comment.strip()
        )

        comment_id = result.get("id")
        author = result.get("author", {})
        author_name = author.get("displayName", "Unknown")
        created = result.get("created")

        logger.info(f"✅ Comment added to {issue_key}: {comment_id}")

        return {
            "comment_id": comment_id,
            "issue_key": issue_key.strip().upper(),
            "author": author_name,
            "body": comment.strip(),
            "created": created,
        }

    except Exception as e:
        logger.error(f"Failed to add comment: {str(e)}")
        raise JiraError(f"Failed to add comment: {str(e)}")


# Tool metadata for MCP registration
TOOL_NAME = "add_jira_comment"
TOOL_DESCRIPTION = "Add a comment to a Jira issue"
TOOL_PARAMETERS = [
    {
        "name": "issue_key",
        "type": "string",
        "description": "Issue key (e.g., 'KAN-123')",
        "required": True,
    },
    {
        "name": "comment",
        "type": "string",
        "description": "Comment text to add",
        "required": True,
    },
]