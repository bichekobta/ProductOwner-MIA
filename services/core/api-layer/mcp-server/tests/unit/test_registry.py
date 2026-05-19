"""Unit tests for registry.py - ToolRegistry."""

import pytest
from app.core.registry import ToolRegistry
from app.core.plugin_base import MCPPlugin, ToolMetadata


class TestToolRegistry:
    """Tests for ToolRegistry class."""
    
    def test_registry_initialization(self, mock_registry):
        """Test that registry initializes empty."""
        assert len(mock_registry._plugins) == 0
        assert len(mock_registry._tools) == 0
    
    def test_register_plugin(self, mock_registry, mock_plugin):
        """Test registering a plugin."""
        mock_registry.register_plugin(mock_plugin)
        
        assert "mock_plugin" in mock_registry._plugins
        assert len(mock_registry._tools) == 1
        assert "test_tool" in mock_registry._tools
    
    def test_register_duplicate_plugin_raises_error(self, mock_registry, mock_plugin):
        """Test that registering duplicate plugin raises error."""
        mock_registry.register_plugin(mock_plugin)
        
        with pytest.raises(ValueError, match="already registered"):
            mock_registry.register_plugin(mock_plugin)
    
    def test_register_unconfigured_plugin_skips(self, mock_registry):
        """Test that unconfigured plugins are skipped."""
        class UnconfiguredPlugin(MCPPlugin):
            @property
            def name(self): return "unconfigured"
            def is_configured(self): return False
            def get_tools(self): return []
        
        plugin = UnconfiguredPlugin()
        mock_registry.register_plugin(plugin)
        
        # Should not be registered
        assert "unconfigured" not in mock_registry._plugins
        assert len(mock_registry._tools) == 0
    
    def test_register_duplicate_tool_name_raises_error(self, mock_registry):
        """Test that duplicate tool names raise error."""
        async def handler1(**kwargs): return {}
        async def handler2(**kwargs): return {}
        
        class Plugin1(MCPPlugin):
            @property
            def name(self): return "plugin1"
            def is_configured(self): return True
            def get_tools(self):
                return [ToolMetadata(
                    name="duplicate_tool",
                    description="From plugin 1",
                    parameters=[],
                    handler=handler1
                )]
        
        class Plugin2(MCPPlugin):
            @property
            def name(self): return "plugin2"
            def is_configured(self): return True
            def get_tools(self):
                return [ToolMetadata(
                    name="duplicate_tool",
                    description="From plugin 2",
                    parameters=[],
                    handler=handler2
                )]
        
        mock_registry.register_plugin(Plugin1())
        
        with pytest.raises(ValueError, match="conflicts"):
            mock_registry.register_plugin(Plugin2())
    
    def test_get_tool(self, mock_registry, mock_plugin):
        """Test getting a tool by name."""
        mock_registry.register_plugin(mock_plugin)
        
        tool = mock_registry.get_tool("test_tool")
        assert tool is not None
        assert tool.name == "test_tool"
    
    def test_get_nonexistent_tool_returns_none(self, mock_registry):
        """Test that getting non-existent tool returns None."""
        tool = mock_registry.get_tool("nonexistent")
        assert tool is None
    
    def test_list_tools(self, mock_registry, mock_plugin):
        """Test listing all tools."""
        mock_registry.register_plugin(mock_plugin)
        
        tools = mock_registry.list_tools()
        assert len(tools) == 1
        assert tools[0]["name"] == "test_tool"
        assert tools[0]["description"] == "A test tool"
        assert "parameters" in tools[0]
    
    def test_list_tools_empty(self, mock_registry):
        """Test listing tools when registry is empty."""
        tools = mock_registry.list_tools()
        assert tools == []
    
    def test_get_plugin(self, mock_registry, mock_plugin):
        """Test getting a plugin by name."""
        mock_registry.register_plugin(mock_plugin)
        
        plugin = mock_registry.get_plugin("mock_plugin")
        assert plugin is not None
        assert plugin.name == "mock_plugin"
    
    def test_get_nonexistent_plugin_returns_none(self, mock_registry):
        """Test that getting non-existent plugin returns None."""
        plugin = mock_registry.get_plugin("nonexistent")
        assert plugin is None
    
    def test_list_plugins(self, mock_registry, mock_plugin):
        """Test listing all plugin names."""
        mock_registry.register_plugin(mock_plugin)
        
        plugins = mock_registry.list_plugins()
        assert plugins == ["mock_plugin"]
    
    @pytest.mark.asyncio
    async def test_startup_all(self, mock_registry):
        """Test starting up all plugins."""
        class TrackablePlugin(MCPPlugin):
            def __init__(self):
                self.started = False
            
            @property
            def name(self): return "trackable"
            def is_configured(self): return True
            def get_tools(self): return []
            
            async def on_startup(self):
                self.started = True
        
        plugin = TrackablePlugin()
        mock_registry.register_plugin(plugin)
        
        assert plugin.started is False
        
        await mock_registry.startup_all()
        
        assert plugin.started is True
    
    @pytest.mark.asyncio
    async def test_startup_with_failing_plugin(self, mock_registry):
        """Test that startup continues even if one plugin fails."""
        class FailingPlugin(MCPPlugin):
            @property
            def name(self): return "failing"
            def is_configured(self): return True
            def get_tools(self): return []
            
            async def on_startup(self):
                raise Exception("Startup failed")
        
        class SuccessPlugin(MCPPlugin):
            def __init__(self):
                self.started = False
            
            @property
            def name(self): return "success"
            def is_configured(self): return True
            def get_tools(self): return []
            
            async def on_startup(self):
                self.started = True
        
        failing = FailingPlugin()
        success = SuccessPlugin()
        
        mock_registry.register_plugin(failing)
        mock_registry.register_plugin(success)
        
        # Should not raise, should log error
        await mock_registry.startup_all()
        
        # Success plugin should still start
        assert success.started is True
    
    @pytest.mark.asyncio
    async def test_shutdown_all(self, mock_registry):
        """Test shutting down all plugins."""
        class TrackablePlugin(MCPPlugin):
            def __init__(self):
                self.stopped = False
            
            @property
            def name(self): return "trackable"
            def is_configured(self): return True
            def get_tools(self): return []
            
            async def on_shutdown(self):
                self.stopped = True
        
        plugin = TrackablePlugin()
        mock_registry.register_plugin(plugin)
        
        assert plugin.stopped is False
        
        await mock_registry.shutdown_all()
        
        assert plugin.stopped is True
    
    @pytest.mark.asyncio
    async def test_shutdown_in_reverse_order(self, mock_registry):
        """Test that plugins are shut down in reverse registration order."""
        shutdown_order = []
        
        class OrderedPlugin(MCPPlugin):
            def __init__(self, plugin_name):
                self._name = plugin_name
            
            @property
            def name(self): return self._name
            def is_configured(self): return True
            def get_tools(self): return []
            
            async def on_shutdown(self):
                shutdown_order.append(self._name)
        
        plugin1 = OrderedPlugin("plugin1")
        plugin2 = OrderedPlugin("plugin2")
        plugin3 = OrderedPlugin("plugin3")
        
        mock_registry.register_plugin(plugin1)
        mock_registry.register_plugin(plugin2)
        mock_registry.register_plugin(plugin3)
        
        await mock_registry.shutdown_all()
        
        # Should be in reverse order
        assert shutdown_order == ["plugin3", "plugin2", "plugin1"]
    
    def test_get_stats(self, mock_registry, mock_plugin):
        """Test getting registry statistics."""
        mock_registry.register_plugin(mock_plugin)
        
        stats = mock_registry.get_stats()
        
        assert stats["plugins_count"] == 1
        assert stats["tools_count"] == 1
        assert "mock_plugin" in stats["plugins"]
        assert "test_tool" in stats["tools"]
    
    def test_clear(self, mock_registry, mock_plugin):
        """Test clearing the registry."""
        mock_registry.register_plugin(mock_plugin)
        
        assert len(mock_registry._plugins) == 1
        assert len(mock_registry._tools) == 1
        
        mock_registry.clear()
        
        assert len(mock_registry._plugins) == 0
        assert len(mock_registry._tools) == 0


