"""Jira Create Task Tool.

MCP tool for creating Tasks in Jira.
"""

import logging
from typing import Any, Dict, List, Optional

from ..exceptions import JiraError, ReadOnlyModeError
from .client import get_jira_client

logger = logging.getLogger("mcp-atlassian.jira.create_task")


async def create_jira_task(
    project_key: str,
    summary: str,
    description: str = "",
    parent_key: Optional[str] = None,
    labels: Optional[List[str]] = None,
    priority: Optional[str] = None,
    read_only: bool = False,
) -> Dict[str, Any]:
    """Create a Task in Jira.

    This is the main tool function that will be registered with the MCP server.

    Args:
        project_key: Jira project key (e.g., "KAN")
        summary: Task title/summary
        description: Task description (optional)
        parent_key: Parent Epic key to link to (optional, e.g., "KAN-123")
        labels: List of labels to add (optional)
        priority: Priority name (e.g., "High", "Medium", "Low")
        read_only: If True, will not actually create the task (dry-run)

    Returns:
        Dictionary with created task details or dry-run result

    Raises:
        ReadOnlyModeError: If server is in read-only mode
        JiraError: If task creation fails
    """
    # Check read-only mode
    if read_only:
        logger.warning(f"Read-only mode: Would create Task '{summary}' in {project_key}")
        raise ReadOnlyModeError(
            "Server is in read-only mode. Task creation is disabled."
        )

    # Validate inputs
    if not project_key or not project_key.strip():
        raise JiraError("project_key is required")

    if not summary or not summary.strip():
        raise JiraError("summary is required")

    # Get Jira client
    client = get_jira_client()

    # Create task
    result = await client.create_task(
        project_key=project_key.strip().upper(),
        summary=summary.strip(),
        description=description.strip() if description else "",
        parent_key=parent_key.strip().upper() if parent_key else None,
        labels=labels,
        priority=priority,
    )

    logger.info(f"✅ Task created successfully: {result['key']}")

    return result


# Tool metadata for MCP registration
TOOL_NAME = "create_jira_task"
TOOL_DESCRIPTION = "Create a Task in Jira (can be linked to an Epic)"
TOOL_PARAMETERS = [
    {
        "name": "project_key",
        "type": "string",
        "description": "Jira project key (e.g., 'KAN')",
        "required": True,
    },
    {
        "name": "summary",
        "type": "string",
        "description": "Task title/summary",
        "required": True,
    },
    {
        "name": "description",
        "type": "string",
        "description": "Task description (optional)",
        "required": False,
    },
    {
        "name": "parent_key",
        "type": "string",
        "description": "Parent Epic key to link to (optional, e.g., 'KAN-123')",
        "required": False,
    },
    {
        "name": "labels",
        "type": "array",
        "description": "List of labels to add (optional)",
        "required": False,
    },
    {
        "name": "priority",
        "type": "string",
        "description": "Priority name (e.g., 'High', 'Medium', 'Low')",
        "required": False,
    },
]