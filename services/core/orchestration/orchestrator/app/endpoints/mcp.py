"""
MCP (Model Context Protocol) endpoints - Extracted from main.py.

This maintains EXACT same behavior as original endpoints.
NO functionality changes - just reorganization into separate module.

Original location: main.py lines 163-225
Week 1 Day 2: Step 2.2 - Extract MCP endpoints
"""

from __future__ import annotations

import logging
from typing import Any, Dict

import httpx
from fastapi import APIRouter, HTTPException

from ..config import settings
from ..models import MCPToolRequest, MCPToolResponse

# Module logger
logger = logging.getLogger(__name__)

# Create router for MCP endpoints
router = APIRouter(prefix="/v1/mcp", tags=["mcp"])


@router.post("/tools", response_model=MCPToolResponse)
async def execute_mcp_tool(request: MCPToolRequest) -> MCPToolResponse:
    """
    Execute MCP tool through MCP Hub.

    Updated to use new MCP Hub format with /mcp/tools/call endpoint.

    Args:
        request: MCP tool request with tool_name, agent_id, and arguments

    Returns:
        MCPToolResponse with success status, result, and error information
    """
    try:
        logger.info(
            f"Executing MCP tool '{request.tool_name}' for agent '{request.agent_id}'"
        )

        # Forward request to MCP Hub using new format
        async with httpx.AsyncClient() as client:
            response = await client.post(
                f"{settings.MCP_HUB_URL}/mcp/tools/call",
                json={"name": request.tool_name, "arguments": request.arguments},
                timeout=60.0,
            )

            if response.status_code == 200:
                result = response.json()
                return MCPToolResponse(
                    success=result.get("success", True),
                    result=result.get("result", {}),
                    error=result.get("error", ""),
                )
            else:
                error_msg = f"MCP Hub returned {response.status_code}: {response.text}"
                return MCPToolResponse(success=False, result={}, error=error_msg)

    except httpx.TimeoutException:
        return MCPToolResponse(
            success=False, result={}, error="MCP tool execution timed out"
        )
    except Exception as e:
        logger.error(f"MCP tool execution error: {str(e)}")
        return MCPToolResponse(
            success=False, result={}, error=f"Error executing MCP tool: {str(e)}"
        )


@router.get("/tools")
async def list_mcp_tools() -> Dict[str, Any]:
    """
    List available MCP tools from MCP Hub.

    This is EXACT replica of original main.py lines 203-225.
    NO logic changes - just moved to separate module.

    Returns:
        Dictionary with available MCP tools from MCP Hub

    Raises:
        HTTPException: If MCP Hub is unavailable or returns error
    """
    try:
        async with httpx.AsyncClient() as client:
            response = await client.get(
                f"{settings.MCP_HUB_URL}/mcp/tools", timeout=10.0
            )

            if response.status_code == 200:
                return response.json()
            else:
                raise HTTPException(
                    status_code=response.status_code,
                    detail=f"Failed to get tools from MCP Hub: {response.text}",
                )

    except httpx.TimeoutException:
        raise HTTPException(status_code=504, detail="MCP Hub timeout")
    except Exception as e:
        logger.error(f"Failed to list MCP tools: {str(e)}")
        raise HTTPException(
            status_code=500, detail=f"Failed to list MCP tools: {str(e)}"
        )
