"""Jira Search Issues Tool.

MCP tool for searching Jira issues using JQL.
"""

import logging
from typing import Any, Dict, List, Optional

from ..exceptions import JiraError
from .client import get_jira_client_async

logger = logging.getLogger("mcp-atlassian.jira.search_issues")


async def search_jira_issues(
    jql: str,
    max_results: int = 50,
    fields: Optional[List[str]] = None,
    project_id: Optional[str] = None,
    user_id: Optional[str] = None,
) -> Dict[str, Any]:
    """Search Jira issues using JQL.

    This is the main tool function that will be registered with the MCP server.

    Args:
        jql: JQL query string (e.g., "project = KAN AND status = 'To Do'")
        max_results: Maximum number of results to return (default: 50, max: 100)
        fields: List of fields to return (optional)
        project_id: Project ID for vault credential resolution (optional)
        user_id: User ID for vault credential resolution (optional)

    Returns:
        Dictionary with search results:
        {
            "total": 10,
            "issues": [
                {
                    "key": "KAN-123",
                    "summary": "...",
                    "status": "To Do",
                    ...
                }
            ]
        }

    Raises:
        JiraError: If search fails
    """
    # Validate inputs
    if not jql or not jql.strip():
        raise JiraError("jql query is required")

    # Limit max_results
    if max_results > 100:
        logger.warning(f"max_results {max_results} exceeds limit, capping at 100")
        max_results = 100

    # Get Jira client with project-specific credentials if provided
    client = await get_jira_client_async(project_id=project_id, user_id=user_id, use_vault=True)

    # Search issues
    logger.info(f"Searching Jira with JQL: {jql}")
    issues = await client.search_issues(
        jql=jql.strip(), max_results=max_results, fields=fields
    )

    logger.info(f"✅ Search completed: {len(issues)} issues found")

    return {"total": len(issues), "issues": issues, "jql": jql}


# Tool metadata for MCP registration
TOOL_NAME = "search_jira_issues"
TOOL_DESCRIPTION = "Search Jira issues using JQL (Jira Query Language)"
TOOL_PARAMETERS = [
    {
        "name": "jql",
        "type": "string",
        "description": "JQL query string (e.g., 'project = KAN AND status = \"To Do\"')",
        "required": True,
    },
    {
        "name": "max_results",
        "type": "number",
        "description": "Maximum number of results to return (default: 50, max: 100)",
        "required": False,
    },
    {
        "name": "fields",
        "type": "array",
        "description": "List of fields to return (optional)",
        "required": False,
    },
    {
        "name": "project_id",
        "type": "string",
        "description": "Project ID for vault credential resolution (optional)",
        "required": False,
    },
    {
        "name": "user_id",
        "type": "string",
        "description": "User ID for vault credential resolution (optional)",
        "required": False,
    },
]