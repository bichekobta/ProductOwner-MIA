"""Base classes for MCP plugins.

This module defines the abstract base classes and data structures
for implementing MCP plugins.
"""

from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Any, Callable, Coroutine, Dict, List
import logging

logger = logging.getLogger(__name__)


@dataclass
class ToolMetadata:
    """Metadata for an MCP tool.
    
    Attributes:
        name: Unique tool name (e.g., 'create_jira_epic')
        description: Human-readable description of what the tool does
        parameters: List of parameter definitions (Pydantic-compatible)
        handler: Async function that executes the tool
    """
    
    name: str
    description: str
    parameters: List[Dict[str, Any]]
    handler: Callable[..., Coroutine[Any, Any, Dict[str, Any]]]
    
    def __post_init__(self):
        """Validate tool metadata."""
        if not self.name:
            raise ValueError("Tool name cannot be empty")
        if not self.description:
            raise ValueError("Tool description cannot be empty")
        if not callable(self.handler):
            raise ValueError("Tool handler must be callable")


class MCPPlugin(ABC):
    """Abstract base class for MCP plugins.
    
    A plugin is a collection of related tools that can be loaded
    into the MCP server. Examples: Atlassian, Bitbucket, GitHub, etc.
    
    Subclasses must implement:
        - name: Property returning plugin identifier
        - is_configured: Method checking if plugin can run
        - get_tools: Method returning list of tool metadata
    
    Optional methods:
        - on_startup: Called when plugin is loaded
        - on_shutdown: Called when plugin is unloaded
    
    Example:
        class MyPlugin(MCPPlugin):
            @property
            def name(self) -> str:
                return "my_plugin"
            
            def is_configured(self) -> bool:
                return os.getenv("MY_API_KEY") is not None
            
            def get_tools(self) -> List[ToolMetadata]:
                return [...]
    """
    
    @property
    @abstractmethod
    def name(self) -> str:
        """Return unique plugin identifier.
        
        Returns:
            Plugin name (e.g., 'atlassian', 'bitbucket', 'github')
            
        Note:
            Must be unique across all plugins. Use lowercase, no spaces.
        """
        pass
    
    @abstractmethod
    def is_configured(self) -> bool:
        """Check if plugin is properly configured and can be used.
        
        Returns:
            True if plugin has all required configuration (API keys, URLs, etc.)
            False if plugin should be skipped
            
        Example:
            def is_configured(self) -> bool:
                return bool(
                    os.getenv("JIRA_URL") and 
                    os.getenv("JIRA_API_TOKEN")
                )
        """
        pass
    
    @abstractmethod
    def get_tools(self) -> List[ToolMetadata]:
        """Return list of tools provided by this plugin.
        
        Returns:
            List of ToolMetadata objects, one per tool
            
        Example:
            def get_tools(self) -> List[ToolMetadata]:
                return [
                    ToolMetadata(
                        name="my_tool",
                        description="Does something useful",
                        parameters=[...],
                        handler=self.handle_my_tool
                    ),
                ]
        """
        pass
    
    async def on_startup(self) -> None:
        """Called when plugin is loaded (optional).
        
        Use this to:
        - Initialize connections
        - Validate configuration
        - Setup resources
        - Log startup information
        
        Note:
            Exceptions here will prevent plugin from loading.
        """
        pass
    
    async def on_shutdown(self) -> None:
        """Called when plugin is unloaded (optional).
        
        Use this to:
        - Close connections
        - Cleanup resources
        - Flush buffers
        - Log shutdown information
        
        Note:
            This may not be called if process is killed forcefully.
        """
        pass
    
    def __repr__(self) -> str:
        """String representation of plugin."""
        return f"<{self.__class__.__name__} name={self.name!r}>"


class ExternalMCPPlugin(MCPPlugin):
    """Plugin that connects to an external MCP server.
    
    This class provides a bridge between the internal plugin architecture
    and external MCP servers running in separate processes/containers.
    
    It automatically:
    - Connects to the external MCP server on startup
    - Fetches available tools from the external server
    - Converts external tools to internal ToolMetadata format
    - Creates proxy handlers that forward calls to the external server
    - Disconnects cleanly on shutdown
    
    Subclasses only need to implement:
    - name: Return the plugin identifier
    - is_configured: Check if external server is configured
    
    Example:
        class GitHubPlugin(ExternalMCPPlugin):
            def __init__(self):
                super().__init__("http://github-mcp-server:8002")
            
            @property
            def name(self) -> str:
                return "github"
            
            def is_configured(self) -> bool:
                return os.getenv("GITHUB_TOKEN") is not None
    
    Attributes:
        mcp_url: URL of the external MCP server
        client: ExternalMCPClient instance for communication
        _tools: Cached list of tools from external server
    """
    
    def __init__(self, mcp_url: str):
        """Initialize external MCP plugin.
        
        Args:
            mcp_url: Base URL of external MCP server (e.g., "http://localhost:8002")
        """
        from .mcp_client import ExternalMCPClient
        
        self.mcp_url = mcp_url
        self.client = ExternalMCPClient(mcp_url)
        self._tools: List[ToolMetadata] = []
        logger.debug(f"Initialized ExternalMCPPlugin for {mcp_url}")
    
    async def on_startup(self) -> None:
        """Connect to external MCP server and load tools.
        
        This method:
        1. Attempts to connect to the external MCP server
        2. Fetches the list of available tools
        3. Converts them to ToolMetadata format
        4. Caches them for later use
        
        If connection fails, logs a warning but doesn't raise an exception,
        allowing the server to start with degraded functionality.
        """
        logger.info(f"🚀 Starting external MCP plugin: {self.name}")
        
        if not self.is_configured():
            logger.warning(f"⚠️ Plugin '{self.name}' not configured - skipping")
            return
        
        # Attempt to connect
        connected = await self.client.connect()
        if not connected:
            logger.warning(
                f"⚠️ Could not connect to external MCP server: {self.mcp_url} "
                f"- Plugin '{self.name}' will have 0 tools available"
            )
            return
        
        # Fetch and convert tools
        try:
            external_tools = await self.client.list_tools()
            self._tools = self._convert_tools(external_tools)
            logger.info(
                f"✅ Loaded {len(self._tools)} tools from external MCP: {self.name}"
            )
        except Exception as e:
            logger.error(
                f"❌ Error loading tools from {self.mcp_url}: {e} "
                f"- Plugin '{self.name}' will have 0 tools"
            )
            self._tools = []
    
    async def on_shutdown(self) -> None:
        """Disconnect from external MCP server.
        
        Ensures clean shutdown and resource cleanup.
        """
        logger.info(f"🛑 Shutting down external MCP plugin: {self.name}")
        try:
            await self.client.disconnect()
        except Exception as e:
            logger.error(f"⚠️ Error during shutdown of plugin '{self.name}': {e}")
    
    def get_tools(self) -> List[ToolMetadata]:
        """Return tools from external MCP server.
        
        Returns:
            List of ToolMetadata objects for tools available from external server.
            Empty list if connection failed or no tools available.
        """
        return self._tools
    
    def _convert_tools(self, external_tools: List[Dict[str, Any]]) -> List[ToolMetadata]:
        """Convert external tool definitions to ToolMetadata format.
        
        For each external tool, creates:
        1. A ToolMetadata object with the tool's name, description, and parameters
        2. A proxy handler that forwards calls to the external MCP server
        
        Args:
            external_tools: List of tool definitions from external MCP server
            
        Returns:
            List of ToolMetadata objects ready for registration
            
        Note:
            The handler is a closure that captures the tool name and uses
            the MCP client to forward the call to the external server.
        """
        tools = []
        
        for tool_data in external_tools:
            tool_name = tool_data.get("name", "")
            
            if not tool_name:
                logger.warning(f"⚠️ Skipping tool with empty name from {self.mcp_url}")
                continue
            
            # Create a proxy handler for this tool
            # We use a closure to capture tool_name for each iteration
            def make_handler(captured_tool_name: str):
                async def handler(**kwargs) -> Dict[str, Any]:
                    """Proxy handler that forwards call to external MCP server."""
                    try:
                        result = await self.client.call_tool(captured_tool_name, kwargs)
                        return result
                    except Exception as e:
                        logger.error(
                            f"❌ Error executing external tool '{captured_tool_name}': {e}"
                        )
                        raise
                return handler
            
            # Create the handler for this specific tool
            tool_handler = make_handler(tool_name)
            
            # Create ToolMetadata
            try:
                tool_metadata = ToolMetadata(
                    name=tool_name,
                    description=tool_data.get("description", ""),
                    parameters=tool_data.get("parameters", []),
                    handler=tool_handler
                )
                tools.append(tool_metadata)
                logger.debug(f"✅ Converted external tool: {tool_name}")
            except Exception as e:
                logger.warning(
                    f"⚠️ Failed to convert tool '{tool_name}' from {self.mcp_url}: {e}"
                )
                continue
        
        return tools
    
    def __repr__(self) -> str:
        """String representation of external plugin."""
        status = "connected" if self.client.is_connected else "disconnected"
        return (
            f"<{self.__class__.__name__} "
            f"name={self.name!r} "
            f"url={self.mcp_url!r} "
            f"tools={len(self._tools)} "
            f"status={status}>"
        )


