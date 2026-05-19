"""Unit tests for plugin_base.py - MCPPlugin and ToolMetadata."""

import pytest
from app.core.plugin_base import MCPPlugin, ToolMetadata


class TestToolMetadata:
    """Tests for ToolMetadata dataclass."""
    
    def test_create_valid_tool_metadata(self, sample_tool_metadata):
        """Test creating valid tool metadata."""
        assert sample_tool_metadata.name == "test_tool"
        assert sample_tool_metadata.description == "A test tool"
        assert len(sample_tool_metadata.parameters) == 1
        assert callable(sample_tool_metadata.handler)
    
    def test_tool_metadata_requires_name(self):
        """Test that tool name is required."""
        async def dummy(): return {}
        
        with pytest.raises(ValueError, match="name cannot be empty"):
            ToolMetadata(
                name="",
                description="Test",
                parameters=[],
                handler=dummy
            )
    
    def test_tool_metadata_requires_description(self):
        """Test that tool description is required."""
        async def dummy(): return {}
        
        with pytest.raises(ValueError, match="description cannot be empty"):
            ToolMetadata(
                name="test",
                description="",
                parameters=[],
                handler=dummy
            )
    
    def test_tool_metadata_requires_callable_handler(self):
        """Test that handler must be callable."""
        with pytest.raises(ValueError, match="handler must be callable"):
            ToolMetadata(
                name="test",
                description="Test",
                parameters=[],
                handler="not_callable"
            )
    
    @pytest.mark.asyncio
    async def test_tool_handler_can_be_called(self, sample_tool_metadata):
        """Test that tool handler can be executed."""
        result = await sample_tool_metadata.handler(param1="value1")
        assert result["result"] == "success"
        assert result["args"]["param1"] == "value1"


class TestMCPPlugin:
    """Tests for MCPPlugin abstract base class."""
    
    def test_cannot_instantiate_abstract_class(self):
        """Test that MCPPlugin cannot be instantiated directly."""
        with pytest.raises(TypeError):
            MCPPlugin()
    
    def test_plugin_requires_name_property(self):
        """Test that plugin must implement name property."""
        class IncompletePlugin(MCPPlugin):
            def is_configured(self): return True
            def get_tools(self): return []
        
        with pytest.raises(TypeError):
            IncompletePlugin()
    
    def test_plugin_requires_is_configured(self):
        """Test that plugin must implement is_configured."""
        class IncompletePlugin(MCPPlugin):
            @property
            def name(self): return "test"
            def get_tools(self): return []
        
        with pytest.raises(TypeError):
            IncompletePlugin()
    
    def test_plugin_requires_get_tools(self):
        """Test that plugin must implement get_tools."""
        class IncompletePlugin(MCPPlugin):
            @property
            def name(self): return "test"
            def is_configured(self): return True
        
        with pytest.raises(TypeError):
            IncompletePlugin()
    
    def test_complete_plugin_implementation(self, mock_plugin):
        """Test that complete plugin can be instantiated."""
        assert mock_plugin.name == "mock_plugin"
        assert mock_plugin.is_configured() is True
        assert len(mock_plugin.get_tools()) == 1
    
    @pytest.mark.asyncio
    async def test_plugin_lifecycle_hooks(self):
        """Test that plugin lifecycle hooks can be called."""
        class TestPlugin(MCPPlugin):
            def __init__(self):
                self.started = False
                self.stopped = False
            
            @property
            def name(self): return "test"
            def is_configured(self): return True
            def get_tools(self): return []
            
            async def on_startup(self):
                self.started = True
            
            async def on_shutdown(self):
                self.stopped = True
        
        plugin = TestPlugin()
        
        # Initially false
        assert plugin.started is False
        assert plugin.stopped is False
        
        # After startup
        await plugin.on_startup()
        assert plugin.started is True
        
        # After shutdown
        await plugin.on_shutdown()
        assert plugin.stopped is True
    
    def test_plugin_repr(self, mock_plugin):
        """Test plugin string representation."""
        repr_str = repr(mock_plugin)
        assert "MockPlugin" in repr_str
        assert "mock_plugin" in repr_str


