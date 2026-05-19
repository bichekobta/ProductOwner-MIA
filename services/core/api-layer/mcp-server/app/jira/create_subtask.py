"""Jira Create Subtask Tool.

MCP tool for creating Subtasks in Jira.
"""

import logging
from typing import Any, Dict, List, Optional

from ..exceptions import JiraError, ReadOnlyModeError
from .client import get_jira_client

logger = logging.getLogger("mcp-atlassian.jira.create_subtask")


async def create_jira_subtask(
    parent_key: str,
    summary: str,
    description: str = "",
    labels: Optional[List[str]] = None,
    read_only: bool = False,
) -> Dict[str, Any]:
    """Create a Subtask in Jira.

    This is the main tool function that will be registered with the MCP server.

    Args:
        parent_key: Parent Task/Story key (e.g., "KAN-124")
        summary: Subtask title/summary
        description: Subtask description (optional)
        labels: List of labels to add (optional)
        read_only: If True, will not actually create the subtask (dry-run)

    Returns:
        Dictionary with created subtask details or dry-run result

    Raises:
        ReadOnlyModeError: If server is in read-only mode
        JiraError: If subtask creation fails
    """
    # Check read-only mode
    if read_only:
        logger.warning(
            f"Read-only mode: Would create Subtask '{summary}' under {parent_key}"
        )
        raise ReadOnlyModeError(
            "Server is in read-only mode. Subtask creation is disabled."
        )

    # Validate inputs
    if not parent_key or not parent_key.strip():
        raise JiraError("parent_key is required")

    if not summary or not summary.strip():
        raise JiraError("summary is required")

    # Get Jira client
    client = get_jira_client()

    # Create subtask
    result = await client.create_subtask(
        parent_key=parent_key.strip().upper(),
        summary=summary.strip(),
        description=description.strip() if description else "",
        labels=labels,
    )

    logger.info(f"✅ Subtask created successfully: {result['key']}")

    return result


# Tool metadata for MCP registration
TOOL_NAME = "create_jira_subtask"
TOOL_DESCRIPTION = "Create a Subtask in Jira (linked to a parent Task)"
TOOL_PARAMETERS = [
    {
        "name": "parent_key",
        "type": "string",
        "description": "Parent Task/Story key (e.g., 'KAN-124')",
        "required": True,
    },
    {
        "name": "summary",
        "type": "string",
        "description": "Subtask title/summary",
        "required": True,
    },
    {
        "name": "description",
        "type": "string",
        "description": "Subtask description (optional)",
        "required": False,
    },
    {
        "name": "labels",
        "type": "array",
        "description": "List of labels to add (optional)",
        "required": False,
    },
]