"""Unit tests for router.py - Automatic routing."""

import pytest
from fastapi import HTTPException

from app.core.router import route_tool_call, MCPCallToolRequest, MCPCallToolResponse
from app.core import registry
from app.core.plugin_base import ToolMetadata


class TestMCPCallToolRequest:
    """Tests for MCPCallToolRequest model."""
    
    def test_create_request_with_arguments(self):
        """Test creating request with arguments."""
        request = MCPCallToolRequest(
            name="test_tool",
            arguments={"param1": "value1"}
        )
        
        assert request.name == "test_tool"
        assert request.arguments == {"param1": "value1"}
    
    def test_create_request_without_arguments(self):
        """Test creating request without arguments defaults to empty dict."""
        request = MCPCallToolRequest(name="test_tool")
        
        assert request.name == "test_tool"
        assert request.arguments == {}


class TestMCPCallToolResponse:
    """Tests for MCPCallToolResponse model."""
    
    def test_create_success_response(self):
        """Test creating successful response."""
        response = MCPCallToolResponse(
            success=True,
            result={"data": "value"},
            error=""
        )
        
        assert response.success is True
        assert response.result == {"data": "value"}
        assert response.error == ""
    
    def test_create_error_response(self):
        """Test creating error response."""
        response = MCPCallToolResponse(
            success=False,
            result=None,
            error="Something went wrong"
        )
        
        assert response.success is False
        assert response.result is None
        assert response.error == "Something went wrong"


@pytest.mark.asyncio
class TestRouteToolCall:
    """Tests for route_tool_call function."""
    
    async def test_route_existing_tool(self, mock_registry, mock_plugin):
        """Test routing to an existing tool."""
        mock_registry.register_plugin(mock_plugin)
        
        request = MCPCallToolRequest(
            name="test_tool",
            arguments={"param1": "test_value"}
        )
        
        response = await route_tool_call(request)
        
        assert response.success is True
        assert response.result["result"] == "success"
        assert response.result["args"]["param1"] == "test_value"
        assert response.error == ""
    
    async def test_route_nonexistent_tool_raises_404(self, mock_registry):
        """Test routing to non-existent tool raises 404."""
        request = MCPCallToolRequest(
            name="nonexistent_tool",
            arguments={}
        )
        
        with pytest.raises(HTTPException) as exc_info:
            await route_tool_call(request)
        
        assert exc_info.value.status_code == 404
        assert "not found" in str(exc_info.value.detail).lower()
    
    async def test_route_with_invalid_arguments(self, mock_registry):
        """Test routing with invalid arguments returns error response."""
        # Create tool that expects specific argument
        async def strict_handler(required_param: str):
            return {"received": required_param}
        
        tool = ToolMetadata(
            name="strict_tool",
            description="Tool with required params",
            parameters=[{
                "name": "required_param",
                "type": "string",
                "description": "Required parameter",
                "required": True
            }],
            handler=strict_handler
        )
        
        from app.core.plugin_base import MCPPlugin
        
        class StrictPlugin(MCPPlugin):
            @property
            def name(self): return "strict"
            def is_configured(self): return True
            def get_tools(self): return [tool]
        
        mock_registry.register_plugin(StrictPlugin())
        
        # Call with missing argument
        request = MCPCallToolRequest(
            name="strict_tool",
            arguments={}  # Missing required_param
        )
        
        response = await route_tool_call(request)
        
        assert response.success is False
        assert "Invalid arguments" in response.error or "missing" in response.error.lower()
    
    async def test_route_with_handler_exception(self, mock_registry):
        """Test routing when handler raises exception."""
        async def failing_handler(**kwargs):
            raise ValueError("Handler failed")
        
        tool = ToolMetadata(
            name="failing_tool",
            description="Tool that fails",
            parameters=[],
            handler=failing_handler
        )
        
        from app.core.plugin_base import MCPPlugin
        
        class FailingPlugin(MCPPlugin):
            @property
            def name(self): return "failing"
            def is_configured(self): return True
            def get_tools(self): return [tool]
        
        mock_registry.register_plugin(FailingPlugin())
        
        request = MCPCallToolRequest(
            name="failing_tool",
            arguments={}
        )
        
        response = await route_tool_call(request)
        
        assert response.success is False
        assert "Handler failed" in response.error or "execution failed" in response.error.lower()
    
    async def test_route_preserves_http_exceptions(self, mock_registry):
        """Test that HTTPExceptions are re-raised, not caught."""
        async def http_exception_handler(**kwargs):
            raise HTTPException(status_code=403, detail="Forbidden")
        
        tool = ToolMetadata(
            name="forbidden_tool",
            description="Tool that raises HTTPException",
            parameters=[],
            handler=http_exception_handler
        )
        
        from app.core.plugin_base import MCPPlugin
        
        class HTTPExceptionPlugin(MCPPlugin):
            @property
            def name(self): return "http_exc"
            def is_configured(self): return True
            def get_tools(self): return [tool]
        
        mock_registry.register_plugin(HTTPExceptionPlugin())
        
        request = MCPCallToolRequest(
            name="forbidden_tool",
            arguments={}
        )
        
        # Should re-raise HTTPException, not catch it
        with pytest.raises(HTTPException) as exc_info:
            await route_tool_call(request)
        
        assert exc_info.value.status_code == 403
    
    async def test_route_with_empty_arguments(self, mock_registry):
        """Test routing with no arguments works."""
        async def no_arg_handler():
            return {"status": "ok"}
        
        tool = ToolMetadata(
            name="no_arg_tool",
            description="Tool with no arguments",
            parameters=[],
            handler=no_arg_handler
        )
        
        from app.core.plugin_base import MCPPlugin
        
        class NoArgPlugin(MCPPlugin):
            @property
            def name(self): return "no_arg"
            def is_configured(self): return True
            def get_tools(self): return [tool]
        
        mock_registry.register_plugin(NoArgPlugin())
        
        request = MCPCallToolRequest(
            name="no_arg_tool",
            arguments={}
        )
        
        response = await route_tool_call(request)
        
        assert response.success is True
        assert response.result == {"status": "ok"}
    
    async def test_route_with_complex_result(self, mock_registry):
        """Test routing with complex result object."""
        async def complex_handler(**kwargs):
            return {
                "nested": {
                    "data": [1, 2, 3],
                    "meta": {"count": 3}
                },
                "timestamp": "2025-01-01",
                "success": True
            }
        
        tool = ToolMetadata(
            name="complex_tool",
            description="Tool with complex result",
            parameters=[],
            handler=complex_handler
        )
        
        from app.core.plugin_base import MCPPlugin
        
        class ComplexPlugin(MCPPlugin):
            @property
            def name(self): return "complex"
            def is_configured(self): return True
            def get_tools(self): return [tool]
        
        mock_registry.register_plugin(ComplexPlugin())
        
        request = MCPCallToolRequest(
            name="complex_tool",
            arguments={}
        )
        
        response = await route_tool_call(request)
        
        assert response.success is True
        assert response.result["nested"]["data"] == [1, 2, 3]
        assert response.result["nested"]["meta"]["count"] == 3


