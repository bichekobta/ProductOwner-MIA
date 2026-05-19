"""MCP Client for Orchestrator.

This client provides a simple interface to call MCP Hub tools from the Orchestrator.
It handles HTTP communication, error handling, and provides typed methods for common operations.
"""

import logging
from typing import Any, Dict, List, Optional

import httpx

logger = logging.getLogger(__name__)


class MCPClient:
    """Client for calling MCP Hub tools.

    This client provides:
    - Low-level tool execution (call_tool)
    - High-level typed methods for Jira operations
    - High-level typed methods for Confluence operations
    - Error handling and logging
    """

    def __init__(self, base_url: str = "http://mcp-hub:8001"):
        """Initialize MCP client.

        Args:
            base_url: Base URL of MCP Hub (default: http://mcp-hub:8001)
        """
        self.base_url = base_url
        self.timeout = 60.0  # Default timeout for tool calls

    async def call_tool(
        self, tool_name: str, arguments: Dict[str, Any], timeout: Optional[float] = None
    ) -> Dict[str, Any]:
        """Call an MCP tool.

        Args:
            tool_name: Name of the tool to execute
            arguments: Tool arguments
            timeout: Optional timeout override

        Returns:
            Tool execution result

        Raises:
            Exception: If tool execution fails
        """
        try:
            logger.info(f"Calling MCP tool: {tool_name}")
            logger.debug(f"Arguments: {arguments}")

            async with httpx.AsyncClient(timeout=timeout or self.timeout) as client:
                response = await client.post(
                    f"{self.base_url}/mcp/tools/call",
                    json={"name": tool_name, "arguments": arguments},
                )
                response.raise_for_status()
                result = response.json()

                if not result.get("success"):
                    error = result.get("error", "Unknown error")
                    logger.error(f"MCP tool failed: {error}")
                    raise Exception(f"MCP tool '{tool_name}' failed: {error}")

                logger.info(f"✅ MCP tool executed: {tool_name}")
                return result.get("result", {})

        except httpx.TimeoutException:
            logger.error(f"MCP tool timeout: {tool_name}")
            raise Exception(f"MCP tool '{tool_name}' timed out")
        except httpx.HTTPError as e:
            logger.error(f"MCP HTTP error: {str(e)}")
            raise Exception(f"MCP HTTP error: {str(e)}")
        except Exception as e:
            logger.error(f"MCP tool error: {str(e)}")
            raise

    async def list_tools(self) -> List[Dict[str, Any]]:
        """List available MCP tools.

        Returns:
            List of tool definitions
        """
        try:
            async with httpx.AsyncClient(timeout=10.0) as client:
                response = await client.get(f"{self.base_url}/mcp/tools")
                response.raise_for_status()
                data = response.json()
                return data.get("tools", [])
        except Exception as e:
            logger.error(f"Failed to list MCP tools: {str(e)}")
            return []

    # ============================================
    # JIRA METHODS
    # ============================================

    async def create_jira_epic(
        self,
        project_key: str,
        summary: str,
        description: str = "",
        labels: Optional[List[str]] = None,
    ) -> Dict[str, Any]:
        """Create an Epic in Jira via MCP Hub.

        Args:
            project_key: Jira project key (e.g., "KAN")
            summary: Epic title
            description: Epic description (optional)
            labels: Labels to add (optional)

        Returns:
            Created epic details with key, id, url
        """
        return await self.call_tool(
            "create_jira_epic",
            {
                "project_key": project_key,
                "summary": summary,
                "description": description,
                "labels": labels or [],
            },
        )

    async def create_jira_task(
        self,
        project_key: str,
        summary: str,
        description: str = "",
        parent_key: Optional[str] = None,
        labels: Optional[List[str]] = None,
        priority: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Create a Task in Jira via MCP Hub.

        Args:
            project_key: Jira project key
            summary: Task title
            description: Task description (optional)
            parent_key: Parent Epic key (optional)
            labels: Labels to add (optional)
            priority: Priority (optional)

        Returns:
            Created task details
        """
        return await self.call_tool(
            "create_jira_task",
            {
                "project_key": project_key,
                "summary": summary,
                "description": description,
                "parent_key": parent_key,
                "labels": labels or [],
                "priority": priority,
            },
        )

    async def create_jira_subtask(
        self,
        parent_key: str,
        summary: str,
        description: str = "",
        labels: Optional[List[str]] = None,
    ) -> Dict[str, Any]:
        """Create a Subtask in Jira via MCP Hub.

        Args:
            parent_key: Parent Task key
            summary: Subtask title
            description: Subtask description (optional)
            labels: Labels to add (optional)

        Returns:
            Created subtask details
        """
        return await self.call_tool(
            "create_jira_subtask",
            {
                "parent_key": parent_key,
                "summary": summary,
                "description": description,
                "labels": labels or [],
            },
        )

    async def search_jira_issues(
        self, jql: str, max_results: int = 50
    ) -> Dict[str, Any]:
        """Search Jira issues via MCP Hub.

        Args:
            jql: JQL query string
            max_results: Maximum results (default: 50)

        Returns:
            Search results with issues list
        """
        return await self.call_tool(
            "search_jira_issues", {"jql": jql, "max_results": max_results}
        )

    async def get_jira_issue(self, issue_key: str) -> Dict[str, Any]:
        """Get Jira issue details via MCP Hub.

        Args:
            issue_key: Issue key (e.g., "KAN-123")

        Returns:
            Issue details
        """
        return await self.call_tool("get_jira_issue", {"issue_key": issue_key})

    async def update_jira_issue(
        self,
        issue_key: str,
        summary: Optional[str] = None,
        description: Optional[str] = None,
        labels: Optional[List[str]] = None,
    ) -> Dict[str, Any]:
        """Update Jira issue via MCP Hub.

        Args:
            issue_key: Issue key to update
            summary: New summary (optional)
            description: New description (optional)
            labels: New labels (optional)

        Returns:
            Updated issue details
        """
        return await self.call_tool(
            "update_jira_issue",
            {
                "issue_key": issue_key,
                "summary": summary,
                "description": description,
                "labels": labels,
            },
        )

    async def add_jira_comment(self, issue_key: str, comment: str) -> Dict[str, Any]:
        """Add comment to Jira issue via MCP Hub.

        Args:
            issue_key: Issue key
            comment: Comment text

        Returns:
            Comment details
        """
        return await self.call_tool(
            "add_jira_comment", {"issue_key": issue_key, "comment": comment}
        )

    async def transition_jira_issue(
        self, issue_key: str, transition_name: str, comment: Optional[str] = None
    ) -> Dict[str, Any]:
        """Transition Jira issue to new status via MCP Hub.

        Args:
            issue_key: Issue key
            transition_name: Target status (e.g., "In Progress", "Done")
            comment: Optional comment

        Returns:
            Transition result
        """
        return await self.call_tool(
            "transition_jira_issue",
            {
                "issue_key": issue_key,
                "transition_name": transition_name,
                "comment": comment,
            },
        )

    # ============================================
    # CONFLUENCE METHODS
    # ============================================

    async def create_confluence_page(
        self,
        space_key: str,
        title: str,
        content: str,
        parent_id: Optional[str] = None,
        content_format: str = "markdown",
    ) -> Dict[str, Any]:
        """Create Confluence page via MCP Hub.

        Args:
            space_key: Space key (e.g., "MFS")
            title: Page title
            content: Page content (Markdown or HTML)
            parent_id: Parent page ID (optional)
            content_format: "markdown" or "html" (default: "markdown")

        Returns:
            Created page details with id, title, url
        """
        return await self.call_tool(
            "create_confluence_page",
            {
                "space_key": space_key,
                "title": title,
                "content": content,
                "parent_id": parent_id,
                "content_format": content_format,
            },
        )

    async def get_confluence_page(
        self, page_id: str, include_content: bool = True
    ) -> Dict[str, Any]:
        """Get Confluence page via MCP Hub.

        Args:
            page_id: Page ID
            include_content: Include page content (default: True)

        Returns:
            Page details
        """
        return await self.call_tool(
            "get_confluence_page",
            {"page_id": page_id, "include_content": include_content},
        )

    async def search_confluence_pages(
        self, query: str, space_key: Optional[str] = None, max_results: int = 25
    ) -> Dict[str, Any]:
        """Search Confluence pages via MCP Hub.

        Args:
            query: Search query
            space_key: Filter by space (optional)
            max_results: Maximum results (default: 25)

        Returns:
            Search results with pages list
        """
        return await self.call_tool(
            "search_confluence_pages",
            {"query": query, "space_key": space_key, "max_results": max_results},
        )

    async def update_confluence_page(
        self,
        page_id: str,
        title: Optional[str] = None,
        content: Optional[str] = None,
        content_format: str = "markdown",
    ) -> Dict[str, Any]:
        """Update Confluence page via MCP Hub.

        Args:
            page_id: Page ID to update
            title: New title (optional)
            content: New content (optional)
            content_format: "markdown" or "html" (default: "markdown")

        Returns:
            Updated page details
        """
        return await self.call_tool(
            "update_confluence_page",
            {
                "page_id": page_id,
                "title": title,
                "content": content,
                "content_format": content_format,
            },
        )

    async def get_confluence_spaces(self) -> Dict[str, Any]:
        """Get list of Confluence spaces via MCP Hub.

        Returns:
            List of accessible spaces
        """
        return await self.call_tool("get_confluence_spaces", {})

    async def health_check(self) -> Dict[str, Any]:
        """Check MCP Hub health.

        Returns:
            Health status
        """
        try:
            async with httpx.AsyncClient(timeout=5.0) as client:
                response = await client.get(f"{self.base_url}/health")
                response.raise_for_status()
                return response.json()
        except Exception as e:
            logger.error(f"MCP Hub health check failed: {str(e)}")
            return {"status": "unhealthy", "error": str(e)}


# Singleton instance
_mcp_client: Optional[MCPClient] = None


def get_mcp_client(base_url: Optional[str] = None) -> MCPClient:
    """Get or create MCP client singleton.

    Args:
        base_url: Optional base URL override

    Returns:
        MCPClient instance
    """
    global _mcp_client

    if _mcp_client is None or base_url:
        _mcp_client = MCPClient(base_url or "http://mcp-hub:8001")

    return _mcp_client