"""Confluence Add Comment Tool.

MCP tool for adding comments to Confluence pages.
"""

import logging
from typing import Any, Dict

from ..exceptions import ConfluenceError, ReadOnlyModeError
from .client import get_confluence_client

logger = logging.getLogger("mcp-atlassian.confluence.add_comment")


async def add_confluence_comment(
    page_id: str,
    comment: str,
    read_only: bool = False,
) -> Dict[str, Any]:
    """Add a comment to a Confluence page.

    This is the main tool function that will be registered with the MCP server.

    Args:
        page_id: Page ID
        comment: Comment text to add
        read_only: If True, will not actually add comment (dry-run)

    Returns:
        Dictionary with comment details:
        {
            "comment_id": "123456",
            "page_id": "2850817",
            "author": "Carlos Bermudez",
            "body": "Comment text",
            "created": "2025-10-05T10:00:00Z"
        }

    Raises:
        ReadOnlyModeError: If server is in read-only mode
        ConfluenceError: If comment addition fails
    """
    # Check read-only mode
    if read_only:
        logger.warning(f"Read-only mode: Would add comment to page {page_id}")
        raise ReadOnlyModeError(
            "Server is in read-only mode. Adding comments is disabled."
        )

    # Validate inputs
    if not page_id or not page_id.strip():
        raise ConfluenceError("page_id is required")

    if not comment or not comment.strip():
        raise ConfluenceError("comment text is required")

    # Get Confluence client
    client = get_confluence_client()

    logger.info(f"Adding comment to page: {page_id}")

    try:
        # Add comment to page
        result = client.confluence.add_comment(
            page_id=page_id.strip(), text=comment.strip()
        )

        comment_id = result.get("id")
        author = result.get("author", {})
        author_name = author.get("displayName", "Unknown")
        created = result.get("created")

        logger.info(f"✅ Comment added to page {page_id}: {comment_id}")

        return {
            "comment_id": comment_id,
            "page_id": page_id.strip(),
            "author": author_name,
            "body": comment.strip(),
            "created": created,
        }

    except Exception as e:
        logger.error(f"Failed to add comment: {str(e)}")
        raise ConfluenceError(f"Failed to add comment: {str(e)}")


# Tool metadata for MCP registration
TOOL_NAME = "add_confluence_comment"
TOOL_DESCRIPTION = "Add a comment to a Confluence page"
TOOL_PARAMETERS = [
    {
        "name": "page_id",
        "type": "string",
        "description": "Page ID",
        "required": True,
    },
    {
        "name": "comment",
        "type": "string",
        "description": "Comment text to add",
        "required": True,
    },
]