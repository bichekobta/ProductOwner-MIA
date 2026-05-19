"""MCP Server - Plugin Architecture Implementation.

This is the NEW implementation using plugin architecture.
Replaces manual if/elif routing with automatic registry-based routing.

Key improvements:
- 200 lines vs 554 lines (64% reduction)
- No manual tool routing (was 20+ if/elif)
- Easy to add new plugins
- Maintains 100% API compatibility
- Same endpoints, same responses

Migration status: TESTING (side-by-side with main.py)
Port: 8002 (for testing, will use 8001 after validation)
"""

import logging
from typing import Any, Dict

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import Response
from prometheus_client import Counter, Histogram, Gauge, generate_latest

from .config import settings
from .core import registry, route_tool_call, MCPCallToolRequest, MCPCallToolResponse
from .plugins import AtlassianPlugin
from .plugins.github_proxy import GitHubPlugin

# ============================================
# PROMETHEUS METRICS (Fase 2 - Enhanced)
# ============================================

# Existing metrics
mcp_requests_total = Counter(
    'mcp_requests_total',
    'Total MCP requests',
    ['method', 'status']
)

mcp_request_duration = Histogram(
    'mcp_request_duration_seconds',
    'MCP request duration',
    ['method']
)

# New metrics (Fase 2)
mcp_tool_errors_total = Counter(
    'mcp_tool_errors_total',
    'Total MCP tool errors by type',
    ['tool_name', 'error_type', 'plugin']
)

mcp_plugin_availability = Gauge(
    'mcp_plugin_availability',
    'Plugin availability (1=up, 0=down)',
    ['plugin']
)

mcp_concurrent_requests = Gauge(
    'mcp_concurrent_requests',
    'Current number of concurrent requests'
)

mcp_request_size_bytes = Histogram(
    'mcp_request_size_bytes',
    'Request payload size in bytes',
    ['method'],
    buckets=[100, 1000, 10000, 100000, 1000000]  # 100B to 1MB
)

mcp_response_size_bytes = Histogram(
    'mcp_response_size_bytes',
    'Response payload size in bytes',
    ['method'],
    buckets=[100, 1000, 10000, 100000, 1000000, 10000000]  # 100B to 10MB
)

# Configure logging
logging.basicConfig(
    level=getattr(logging, settings.log_level.upper(), logging.INFO),
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
)
logger = logging.getLogger("mcp-server")

# 🐛 DEBUG: Enable remote debugging with debugpy
if settings.enable_debugpy:
    try:
        import debugpy
        
        debugpy.listen(("0.0.0.0", settings.debugpy_port))
        logger.info(f"🐛 [MCP-SERVER] Debugpy listening on port {settings.debugpy_port}")
        # Uncomment next line to wait for debugger to attach before starting
        # debugpy.wait_for_client()
    except ImportError:
        logger.warning("debugpy not installed, remote debugging disabled")


# ============================================
# FASTAPI APP
# ============================================

app = FastAPI(
    title="IA-Factory MCP Server",
    version="2.1.0",
    description="MCP server with hybrid architecture (internal + external plugins via stdio bridge)",
)

# Add CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Fase 4.3: Security Headers Middleware
@app.middleware("http")
async def add_security_headers(request, call_next):
    """Add security headers to all responses.
    
    Fase 4.3: Protection against common web vulnerabilities.
    """
    response = await call_next(request)
    
    # Prevent MIME type sniffing
    response.headers["X-Content-Type-Options"] = "nosniff"
    
    # Prevent clickjacking
    response.headers["X-Frame-Options"] = "DENY"
    
    # Enable XSS protection (legacy browsers)
    response.headers["X-XSS-Protection"] = "1; mode=block"
    
    # Referrer policy
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    
    # Content Security Policy (restrictive)
    response.headers["Content-Security-Policy"] = "default-src 'self'; script-src 'self'; object-src 'none'"
    
    return response


# ============================================
# STARTUP / SHUTDOWN
# ============================================


@app.on_event("startup")
async def startup_event():
    """Initialize MCP server and plugins on startup."""
    logger.info("🚀 MCP Server starting (Hybrid Architecture v2.1)...")
    
    # Register plugins
    logger.info("📦 Registering plugins...")
    
    # Register Atlassian plugin (internal Python plugin)
    try:
        atlassian_plugin = AtlassianPlugin()
        registry.register_plugin(atlassian_plugin)
        logger.info("✅ Atlassian plugin registered")
        # Fase 2: Mark plugin as available
        mcp_plugin_availability.labels(plugin="atlassian").set(1)
    except Exception as e:
        logger.error(f"❌ Failed to register Atlassian plugin: {e}", exc_info=True)
        # Fase 2: Mark plugin as unavailable
        mcp_plugin_availability.labels(plugin="atlassian").set(0)
    
    # Register GitHub plugin (external via mcp-proxy)
    if settings.is_github_configured():
        try:
            github_plugin = GitHubPlugin()
            registry.register_plugin(github_plugin)
            logger.info("✅ GitHub plugin registered")
            # Fase 2: Mark plugin as available
            mcp_plugin_availability.labels(plugin="github").set(1)
        except Exception as e:
            logger.error(f"❌ Failed to register GitHub plugin: {e}", exc_info=True)
            # Fase 2: Mark plugin as unavailable
            mcp_plugin_availability.labels(plugin="github").set(0)
    else:
        logger.warning("⚠️ GitHub plugin not configured (missing GITHUB_TOKEN)")
        # Fase 2: Mark plugin as unavailable
        mcp_plugin_availability.labels(plugin="github").set(0)
    
    # Startup all registered plugins
    await registry.startup_all()
    
    # Log summary
    tools_count = len(registry.list_tools())
    plugins_count = len(registry.list_plugins())
    logger.info(f"✅ MCP Server ready with {plugins_count} plugins and {tools_count} tools")


@app.on_event("shutdown")
async def shutdown_event():
    """Cleanup on server shutdown."""
    logger.info("🛑 MCP Server shutting down...")
    await registry.shutdown_all()
    logger.info("✅ MCP Server shutdown complete")


# ============================================
# HEALTH CHECK ENDPOINTS
# ============================================


@app.get("/healthz")
async def healthcheck() -> Dict[str, Any]:
    """Health check endpoint for container orchestration.
    
    Returns:
        Basic health status
    """
    return {
        "status": "ok",
        "server": "mcp-server",
        "architecture": "hybrid",
        "version": "2.1.0",
    }


@app.get("/health")
async def health() -> Dict[str, Any]:
    """Detailed health check with plugin information.
    
    Returns:
        Detailed health status including plugin info
    """
    stats = registry.get_stats()
    
    return {
        "status": "healthy",
        "server": "mcp-server",
        "version": "2.1.0",
        "architecture": "hybrid",
        "plugins": {
            "count": stats["plugins_count"],
            "loaded": stats["plugins"],
        },
        "tools": {
            "count": stats["tools_count"],
        },
        "services": {
            "jira": {
                "configured": settings.is_jira_configured(),
                "url": settings.jira_url if settings.jira_url else None,
            },
            "confluence": {
                "configured": settings.is_confluence_configured(),
                "url": settings.confluence_url if settings.confluence_url else None,
            },
            "github": {
                "configured": settings.is_github_configured(),
                "proxy_url": settings.github_mcp_url if settings.is_github_configured() else None,
            },
        },
        "read_only_mode": settings.read_only,
    }


@app.get("/metrics")
async def metrics():
    """Prometheus metrics endpoint."""
    return Response(
        content=generate_latest(),
        media_type="text/plain"
    )


# ============================================
# MCP TOOL ENDPOINTS
# ============================================


@app.get("/mcp/tools")
async def list_tools() -> Dict[str, Any]:
    """List all available MCP tools from all plugins.
    
    This endpoint is compatible with the original implementation.
    Returns tools in the same format as before.
    
    Returns:
        Dictionary with "tools" key containing list of tool definitions
    """
    return {"tools": registry.list_tools()}


@app.post("/mcp/tools/call", response_model=MCPCallToolResponse)
async def call_tool(request: MCPCallToolRequest) -> MCPCallToolResponse:
    """Execute an MCP tool using automatic routing.
    
    This replaces the manual if/elif routing with automatic dispatch
    based on the tool registry. The tool is looked up and its handler
    is called automatically.
    
    Fase 4: Enhanced with input validation.
    
    Args:
        request: Tool call request with name and arguments
        
    Returns:
        Tool execution result
        
    Note:
        This endpoint is 100% compatible with the original implementation.
        Same request format, same response format.
    """
    import time
    import json
    import sys
    from pydantic import ValidationError
    from app.validators import validate_tool_arguments
    
    start_time = time.time()
    
    # Fase 2: Track concurrent requests
    mcp_concurrent_requests.inc()
    
    # Fase 2: Measure request size
    request_size = sys.getsizeof(json.dumps(request.dict()))
    mcp_request_size_bytes.labels(method=request.name).observe(request_size)
    
    try:
        # Fase 4.1: Validate and sanitize input arguments
        try:
            validated_args = validate_tool_arguments(request.name, request.arguments)
            request.arguments = validated_args
        except ValidationError as e:
            duration = time.time() - start_time
            logger.warning(f"⚠️ Validation error for '{request.name}': {e}")
            mcp_requests_total.labels(method=request.name, status="error").inc()
            mcp_request_duration.labels(method=request.name).observe(duration)
            
            raise HTTPException(
                status_code=400,
                detail=f"Invalid arguments: {e.errors()}"
            )
        
        result = await route_tool_call(request)
        duration = time.time() - start_time
        
        # Fase 2: Measure response size
        response_size = sys.getsizeof(json.dumps(result.dict()))
        mcp_response_size_bytes.labels(method=request.name).observe(response_size)
        
        # Record metrics
        mcp_requests_total.labels(method=request.name, status="success").inc()
        mcp_request_duration.labels(method=request.name).observe(duration)
        
        return result
    except HTTPException as e:
        # HTTP exceptions (4xx, 5xx)
        duration = time.time() - start_time
        error_type = f"http_{e.status_code}"
        plugin = _get_plugin_for_tool(request.name)
        
        # Fase 2: Record error with classification
        mcp_tool_errors_total.labels(
            tool_name=request.name,
            error_type=error_type,
            plugin=plugin
        ).inc()
        mcp_requests_total.labels(method=request.name, status="error").inc()
        mcp_request_duration.labels(method=request.name).observe(duration)
        
        raise
    except Exception as e:
        # Unexpected errors
        duration = time.time() - start_time
        error_type = type(e).__name__
        plugin = _get_plugin_for_tool(request.name)
        
        # Fase 2: Record error with classification
        mcp_tool_errors_total.labels(
            tool_name=request.name,
            error_type=error_type,
            plugin=plugin
        ).inc()
        mcp_requests_total.labels(method=request.name, status="error").inc()
        mcp_request_duration.labels(method=request.name).observe(duration)
        
        raise
    finally:
        # Fase 2: Decrement concurrent requests
        mcp_concurrent_requests.dec()


def _get_plugin_for_tool(tool_name: str) -> str:
    """Helper to get plugin name for a tool."""
    # Get tool from registry
    tools = registry.list_tools()
    for tool in tools:
        if tool.get("name") == tool_name:
            # Plugin name is usually prefix before underscore
            # e.g., jira_create_issue → jira, github_list_repos → github
            if "_" in tool_name:
                return tool_name.split("_")[0]
            return "unknown"
    return "unknown"


# ============================================
# BACKWARDS COMPATIBILITY
# ============================================


@app.get("/mcp/tools/atlassian/{tool_name}")
async def get_tool_info_legacy(tool_name: str) -> Dict[str, Any]:
    """Legacy endpoint for tool info (GET).
    
    Maintained for backwards compatibility with old orchestrator code.
    
    Args:
        tool_name: Name of the tool
        
    Returns:
        Message directing to use new endpoint
    """
    return {
        "tool_name": tool_name,
        "message": "Use POST /mcp/tools/call instead",
        "available": False,
    }


@app.post("/mcp/tools/atlassian/{tool_name}")
async def call_tool_legacy(tool_name: str, payload: Dict[str, Any]) -> Dict[str, Any]:
    """Legacy endpoint for tool execution (POST).
    
    Maintained for backwards compatibility with old orchestrator code.
    Converts old format to new format and calls the standard endpoint.
    
    Args:
        tool_name: Name of the tool to execute
        payload: Payload containing arguments
        
    Returns:
        Tool execution result
    """
    request = MCPCallToolRequest(
        name=tool_name,
        arguments=payload.get("arguments", {})
    )
    response = await call_tool(request)
    return response.dict()


# ============================================
# DEVELOPMENT / DEBUG ENDPOINTS
# ============================================


@app.get("/debug/registry")
async def debug_registry() -> Dict[str, Any]:
    """Debug endpoint to inspect registry state.
    
    Only for development/debugging. Can be disabled in production.
    
    Returns:
        Registry statistics and state
    """
    if not settings.log_level.upper() == "DEBUG":
        raise HTTPException(
            status_code=403,
            detail="Debug endpoints only available when LOG_LEVEL=DEBUG"
        )
    
    return registry.get_stats()


# ============================================
# MAIN ENTRYPOINT
# ============================================


if __name__ == "__main__":
    import uvicorn
    
    # For testing, use port 8002 to run side-by-side with original
    # After validation, this will use port 8001
    port = int(os.getenv("MCP_TEST_PORT", "8002"))
    
    logger.info(f"Starting MCP Server on {settings.host}:{port}")
    logger.info("⚠️  Running in TEST mode (port 8002)")
    logger.info("   Compare with original on port 8001")
    
    uvicorn.run(
        "app.main_new:app",
        host=settings.host,
        port=port,
        log_level=settings.log_level.lower(),
        reload=False,
    )

