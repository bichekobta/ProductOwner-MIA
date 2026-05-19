"""Jira Create Epic Tool.

MCP tool for creating Epics in Jira.
"""

import logging
from typing import Any, Dict, List, Optional

from ..exceptions import JiraError, ReadOnlyModeError
from .client import get_jira_client

logger = logging.getLogger("mcp-atlassian.jira.create_epic")


async def create_jira_epic(
    project_key: str,
    summary: str,
    description: str = "",
    labels: Optional[List[str]] = None,
    read_only: bool = False,
) -> Dict[str, Any]:
    """Create an Epic in Jira.

    This is the main tool function that will be registered with the MCP server.

    Args:
        project_key: Jira project key (e.g., "KAN")
        summary: Epic title/summary
        description: Epic description (optional)
        labels: List of labels to add (optional)
        read_only: If True, will not actually create the epic (dry-run)

    Returns:
        Dictionary with created epic details or dry-run result

    Raises:
        ReadOnlyModeError: If server is in read-only mode
        JiraError: If epic creation fails
    """
    # Check read-only mode
    if read_only:
        logger.warning(f"Read-only mode: Would create Epic '{summary}' in {project_key}")
        raise ReadOnlyModeError(
            "Server is in read-only mode. Epic creation is disabled."
        )

    # Validate inputs
    if not project_key or not project_key.strip():
        raise JiraError("project_key is required")

    if not summary or not summary.strip():
        raise JiraError("summary is required")

    # Get Jira client
    client = get_jira_client()

    # Create epic
    result = await client.create_epic(
        project_key=project_key.strip().upper(),
        summary=summary.strip(),
        description=description.strip() if description else "",
        labels=labels,
    )

    logger.info(f"✅ Epic created successfully: {result['key']}")

    return result


# Tool metadata for MCP registration
TOOL_NAME = "create_jira_epic"
TOOL_DESCRIPTION = "Create an Epic in Jira"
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
        "description": "Epic title/summary",
        "required": True,
    },
    {
        "name": "description",
        "type": "string",
        "description": "Epic description (optional)",
        "required": False,
    },
    {
        "name": "labels",
        "type": "array",
        "description": "List of labels to add (optional)",
        "required": False,
    },
]