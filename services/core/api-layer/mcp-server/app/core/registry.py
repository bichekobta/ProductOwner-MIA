"""Tool registry for MCP server.

This module provides a central registry for all MCP tools loaded from plugins.
"""

import logging
from typing import Any, Dict, List, Optional

from .plugin_base import MCPPlugin, ToolMetadata

logger = logging.getLogger(__name__)


class ToolRegistry:
    """Central registry for all MCP tools.
    
    This class manages the lifecycle of plugins and their tools:
    - Registration of plugins
    - Discovery of tools from plugins
    - Lookup of tools by name
    - Startup/shutdown of plugins
    
    Usage:
        registry = ToolRegistry()
        registry.register_plugin(MyPlugin())
        tool = registry.get_tool("my_tool")
        await registry.startup_all()
    """
    
    def __init__(self):
        """Initialize empty registry."""
        self._plugins: Dict[str, MCPPlugin] = {}
        self._tools: Dict[str, ToolMetadata] = {}
        logger.debug("ToolRegistry initialized")
    
    def register_plugin(self, plugin: MCPPlugin) -> None:
        """Register a plugin and its tools.
        
        Args:
            plugin: Plugin instance to register
            
        Raises:
            ValueError: If plugin name already registered
            ValueError: If tool name conflicts with existing tool
            
        Note:
            If plugin is not configured (is_configured() returns False),
            it will be skipped with a warning.
        """
        plugin_name = plugin.name
        
        # Check for duplicate plugin
        if plugin_name in self._plugins:
            raise ValueError(
                f"Plugin '{plugin_name}' already registered. "
                "Each plugin must have a unique name."
            )
        
        # Check if plugin is configured
        if not plugin.is_configured():
            logger.warning(
                f"Plugin '{plugin_name}' not configured, skipping registration"
            )
            return
        
        # Register plugin
        self._plugins[plugin_name] = plugin
        logger.info(f"📦 Registering plugin: {plugin_name}")
        
        # Register all tools from plugin
        tools = plugin.get_tools()
        for tool in tools:
            # Check for duplicate tool name
            if tool.name in self._tools:
                existing_plugin = None
                for pname, p in self._plugins.items():
                    if any(t.name == tool.name for t in p.get_tools()):
                        existing_plugin = pname
                        break
                raise ValueError(
                    f"Tool '{tool.name}' from plugin '{plugin_name}' "
                    f"conflicts with tool from plugin '{existing_plugin}'"
                )
            
            # Register tool
            self._tools[tool.name] = tool
            logger.debug(f"  ✅ Registered tool: {tool.name}")
        
        logger.info(
            f"✅ Plugin '{plugin_name}' registered with {len(tools)} tools"
        )
    
    def get_tool(self, tool_name: str) -> Optional[ToolMetadata]:
        """Get tool metadata by name.
        
        Args:
            tool_name: Name of the tool to retrieve
            
        Returns:
            ToolMetadata if found, None otherwise
        """
        return self._tools.get(tool_name)
    
    def list_tools(self) -> List[Dict[str, Any]]:
        """List all registered tools in MCP format.
        
        Returns:
            List of tool definitions compatible with MCP protocol
            
        Example:
            [
                {
                    "name": "create_jira_epic",
                    "description": "Create an Epic in Jira",
                    "parameters": [...]
                },
                ...
            ]
        """
        return [
            {
                "name": tool.name,
                "description": tool.description,
                "parameters": tool.parameters,
            }
            for tool in self._tools.values()
        ]
    
    def get_plugin(self, plugin_name: str) -> Optional[MCPPlugin]:
        """Get plugin by name.
        
        Args:
            plugin_name: Name of the plugin to retrieve
            
        Returns:
            MCPPlugin if found, None otherwise
        """
        return self._plugins.get(plugin_name)
    
    def list_plugins(self) -> List[str]:
        """List names of all registered plugins.
        
        Returns:
            List of plugin names
        """
        return list(self._plugins.keys())
    
    async def startup_all(self) -> None:
        """Call startup on all registered plugins.
        
        This should be called during application startup.
        Plugins are started in registration order.
        
        Note:
            If a plugin's on_startup raises an exception,
            it will be logged but won't prevent other plugins
            from starting.
            
        For ExternalMCPPlugins, tools are loaded during on_startup(),
        so we re-register tools after startup.
        """
        logger.info("🚀 Starting all plugins...")
        
        for plugin_name, plugin in self._plugins.items():
            try:
                await plugin.on_startup()
                logger.debug(f"  ✅ Started plugin: {plugin_name}")
                
                # Re-register tools for plugins that load tools during startup
                # (e.g., ExternalMCPPlugin)
                tools = plugin.get_tools()
                new_tools_count = 0
                for tool in tools:
                    if tool.name not in self._tools:
                        self._tools[tool.name] = tool
                        logger.debug(f"  ✅ Registered tool (post-startup): {tool.name}")
                        new_tools_count += 1
                
                if new_tools_count > 0:
                    logger.info(
                        f"✅ Plugin '{plugin_name}' loaded {new_tools_count} tools during startup"
                    )
            except Exception as e:
                logger.error(
                    f"  ❌ Error starting plugin '{plugin_name}': {e}",
                    exc_info=True
                )
        
        logger.info(f"✅ {len(self._plugins)} plugins started")
    
    async def shutdown_all(self) -> None:
        """Call shutdown on all registered plugins.
        
        This should be called during application shutdown.
        Plugins are shut down in reverse registration order.
        
        Note:
            Exceptions during shutdown are logged but don't
            prevent other plugins from shutting down.
        """
        logger.info("🛑 Shutting down all plugins...")
        
        # Shutdown in reverse order
        for plugin_name in reversed(list(self._plugins.keys())):
            plugin = self._plugins[plugin_name]
            try:
                await plugin.on_shutdown()
                logger.debug(f"  ✅ Shutdown plugin: {plugin_name}")
            except Exception as e:
                logger.error(
                    f"  ❌ Error shutting down plugin '{plugin_name}': {e}",
                    exc_info=True
                )
        
        logger.info("✅ All plugins shut down")
    
    def get_stats(self) -> Dict[str, Any]:
        """Get registry statistics.
        
        Returns:
            Dictionary with registry stats
        """
        return {
            "plugins_count": len(self._plugins),
            "tools_count": len(self._tools),
            "plugins": list(self._plugins.keys()),
            "tools": list(self._tools.keys()),
        }
    
    def clear(self) -> None:
        """Clear all registered plugins and tools.
        
        Warning:
            This does NOT call shutdown on plugins.
            Use shutdown_all() first if needed.
        """
        self._plugins.clear()
        self._tools.clear()
        logger.warning("Registry cleared")


# Global registry instance
# This is the singleton registry used by the MCP server
registry = ToolRegistry()


