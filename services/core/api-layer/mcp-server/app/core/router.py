"""Automatic router for MCP tools.

This module provides automatic routing of tool calls to their handlers
based on the tool registry.
"""

import logging
from typing import Any, Dict

from fastapi import HTTPException
from pydantic import BaseModel, Field

from .registry import registry

logger = logging.getLogger(__name__)


class MCPCallToolRequest(BaseModel):
    """Request to call an MCP tool.
    
    This matches the MCP protocol specification for tool calls.
    """
    
    name: str = Field(..., description="Tool name to execute")
    arguments: Dict[str, Any] = Field(
        default_factory=dict,
        description="Tool arguments as key-value pairs"
    )
    
    class Config:
        """Pydantic config."""
        json_schema_extra = {
            "example": {
                "name": "create_jira_epic",
                "arguments": {
                    "project_key": "PROJ",
                    "summary": "Epic title",
                    "description": "Epic description"
                }
            }
        }


class MCPCallToolResponse(BaseModel):
    """Response from MCP tool execution.
    
    This matches the MCP protocol specification for tool responses.
    """
    
    success: bool = Field(..., description="Whether execution succeeded")
    result: Any = Field(None, description="Tool execution result")
    error: str = Field(default="", description="Error message if failed")
    
    class Config:
        """Pydantic config."""
        json_schema_extra = {
            "example": {
                "success": True,
                "result": {
                    "key": "PROJ-123",
                    "id": "10001",
                    "url": "https://jira.example.com/browse/PROJ-123"
                },
                "error": ""
            }
        }


async def route_tool_call(request: MCPCallToolRequest) -> MCPCallToolResponse:
    """Route tool call to appropriate handler automatically.
    
    This function:
    1. Looks up the tool in the registry
    2. Extracts the tool's handler function
    3. Calls the handler with the provided arguments
    4. Returns standardized response
    
    Args:
        request: Tool call request with name and arguments
        
    Returns:
        MCPCallToolResponse with success status, result, and error info
        
    Raises:
        HTTPException: If tool not found (404)
        
    Note:
        Handler exceptions are caught and returned as failed responses
        (not raised), except for HTTPException which is re-raised.
    """
    try:
        logger.info(f"🔀 Routing tool call: {request.name}")
        logger.debug(f"   Arguments: {request.arguments}")
        
        # Get tool from registry
        tool = registry.get_tool(request.name)
        
        if not tool:
            logger.warning(f"❌ Tool not found: {request.name}")
            raise HTTPException(
                status_code=404,
                detail=f"Tool '{request.name}' not found"
            )
        
        # Call tool handler with arguments
        logger.debug(f"   Calling handler: {tool.handler.__name__}")
        result = await tool.handler(**request.arguments)
        
        # Check if result indicates an error
        is_error = False
        error_message = ""
        
        if isinstance(result, dict):
            # Check for MCP error format
            if result.get("isError", False):
                is_error = True
                content = result.get("content", [])
                if content and isinstance(content, list):
                    for item in content:
                        if isinstance(item, dict):
                            text = item.get("text", "")
                            if text:
                                error_message = text
                                break
            
            # Check for error in content text
            content = result.get("content", [])
            if content and isinstance(content, list) and not is_error:
                for item in content:
                    if isinstance(item, dict):
                        text = item.get("text", "")
                        if isinstance(text, str) and ("error" in text.lower() or "failed" in text.lower() or "gen is not defined" in text.lower()):
                            is_error = True
                            error_message = text
                            logger.warning(f"⚠️ Tool '{request.name}' returned error in content: {text[:200]}")
                            break
        
        if is_error:
            logger.error(f"❌ Tool '{request.name}' execution failed: {error_message[:200]}")
            return MCPCallToolResponse(
                success=False,
                result=result,
                error=error_message[:500]
            )
        
        logger.info(f"✅ Tool executed successfully: {request.name}")
        return MCPCallToolResponse(
            success=True,
            result=result,
            error=""
        )
        
    except HTTPException:
        # Re-raise HTTP exceptions (404, etc.)
        raise
        
    except TypeError as e:
        # Invalid arguments (wrong parameter names, missing required, etc.)
        logger.error(f"❌ Invalid arguments for '{request.name}': {e}")
        return MCPCallToolResponse(
            success=False,
            result=None,
            error=f"Invalid arguments: {str(e)}"
        )
        
    except Exception as e:
        # Any other exception during tool execution
        logger.error(
            f"❌ Tool execution error for '{request.name}': {e}",
            exc_info=True
        )
        return MCPCallToolResponse(
            success=False,
            result=None,
            error=f"Tool execution failed: {str(e)}"
        )


def get_tool_info(tool_name: str) -> Dict[str, Any]:
    """Get information about a specific tool.
    
    Args:
        tool_name: Name of the tool
        
    Returns:
        Tool metadata as dictionary
        
    Raises:
        HTTPException: If tool not found (404)
    """
    tool = registry.get_tool(tool_name)
    
    if not tool:
        raise HTTPException(
            status_code=404,
            detail=f"Tool '{tool_name}' not found"
        )
    
    return {
        "name": tool.name,
        "description": tool.description,
        "parameters": tool.parameters,
    }


