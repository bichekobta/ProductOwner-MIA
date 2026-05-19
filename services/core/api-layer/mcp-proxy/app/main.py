"""
MCP Proxy Service - stdio to HTTP Bridge

This service acts as a bridge between HTTP requests and stdio-based MCP servers.
It allows our HTTP-based MCP Hub to communicate with MCP servers that only support stdio.
"""

import asyncio
import json
import logging
import os
from typing import Any, Dict, List, Optional
from contextlib import asynccontextmanager

import httpx
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import Response
from pydantic import BaseModel
from prometheus_client import Counter, Histogram, Gauge, generate_latest

# Import secrets helper (Fase 3)
try:
    from app.secrets import get_github_token
except ImportError:
    # Fallback si no existe el módulo
    get_github_token = None

logger = logging.getLogger("mcp-proxy")
logging.basicConfig(
    level=os.getenv("LOG_LEVEL", "INFO"),
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
)

# ============================================
# PROMETHEUS METRICS (Fase 2 - Enhanced)
# ============================================

# Existing metrics
proxy_requests_total = Counter(
    'proxy_requests_total',
    'Total proxy requests',
    ['method', 'status']
)

proxy_request_duration = Histogram(
    'proxy_request_duration_seconds',
    'Proxy request duration',
    ['method']
)

# New metrics (Fase 2)
proxy_tool_errors_total = Counter(
    'proxy_tool_errors_total',
    'Total proxy tool errors by type',
    ['tool_name', 'error_type']
)

proxy_subprocess_status = Gauge(
    'proxy_subprocess_status',
    'MCP subprocess status (1=running, 0=down)'
)

proxy_buffer_overflows_total = Counter(
    'proxy_buffer_overflows_total',
    'Total buffer overflow events'
)

proxy_concurrent_requests = Gauge(
    'proxy_concurrent_requests',
    'Current number of concurrent proxy requests'
)

# Fase 3.4: Subprocess restart metrics
proxy_subprocess_restarts_total = Counter(
    'proxy_subprocess_restarts_total',
    'Total number of subprocess restarts'
)


# ============================================================================
# Pydantic Models
# ============================================================================

class MCPCallToolRequest(BaseModel):
    """Request to call an MCP tool"""
    name: str
    arguments: Dict[str, Any]


class MCPCallToolResponse(BaseModel):
    """Response from an MCP tool call"""
    content: List[Dict[str, Any]]
    isError: bool = False


class ToolDefinition(BaseModel):
    """MCP tool definition"""
    name: str
    description: str
    inputSchema: Dict[str, Any]


# ============================================================================
# MCP Stdio Client
# ============================================================================

class MCPStdioClient:
    """Client that communicates with MCP servers via stdio
    
    Fase 3.4: Enhanced with auto-restart and health monitoring.
    """
    
    def __init__(self, command: List[str], env: Optional[Dict[str, str]] = None):
        self.command = command
        # ✅ CORREGIDO: Merging correcto - env sobrescriba os.environ
        # Primero copiar todas las variables de entorno del contenedor
        merged_env = os.environ.copy()
        # Luego sobrescriba con las variables específicas pasadas
        if env:
            merged_env.update(env)
        self.env = merged_env
        
        logger.debug(f"Environment variables for subprocess: GITHUB_READ_ONLY={self.env.get('GITHUB_READ_ONLY')}, GITHUB_TOKEN={'***' if self.env.get('GITHUB_PERSONAL_ACCESS_TOKEN') else 'NOT SET'}")
        
        self.process: Optional[asyncio.subprocess.Process] = None
        self._request_id = 0
        self._tools: List[Dict[str, Any]] = []
        self._initialized = False
        self._lock = asyncio.Lock()
        
        # Fase 3.4: Health monitoring
        self._restart_count = 0
        self._max_restart_attempts = 5
        self._last_health_check = 0
        self._health_check_task: Optional[asyncio.Task] = None
    
    async def start(self) -> None:
        """Start the MCP server subprocess"""
        if self.process:
            logger.warning("Process already started")
            return
        
        try:
            logger.info(f"Starting MCP server: {' '.join(self.command)}")
            # Use large buffer limit (10MB) to handle big responses from GitHub MCP
            self.process = await asyncio.create_subprocess_exec(
                *self.command,
                stdin=asyncio.subprocess.PIPE,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
                env=self.env,
                limit=10 * 1024 * 1024  # 10MB buffer limit
            )
            
            # Initialize the MCP protocol
            await self._initialize()
            
            # Fase 3.4: Start health monitoring
            if not self._health_check_task or self._health_check_task.done():
                self._health_check_task = asyncio.create_task(self._health_monitor())
            
            # Update subprocess status metric
            proxy_subprocess_status.set(1)  # 1 = running
            
            logger.info("✅ MCP server started and initialized")
        except Exception as e:
            logger.error(f"❌ Failed to start MCP server: {e}")
            proxy_subprocess_status.set(0)  # 0 = down
            raise
    
    async def _initialize(self) -> None:
        """Initialize the MCP protocol (handshake)"""
        try:
            # Send initialize request
            init_request = {
                "jsonrpc": "2.0",
                "id": self._next_request_id(),
                "method": "initialize",
                "params": {
                    "protocolVersion": "2024-11-05",
                    "capabilities": {
                        "roots": {"listChanged": True},
                        "sampling": {}
                    },
                    "clientInfo": {
                        "name": "mcp-proxy",
                        "version": "1.0.0"
                    }
                }
            }
            
            response = await self._send_request(init_request)
            
            if "error" in response:
                raise Exception(f"Initialize failed: {response['error']}")
            
            # Send initialized notification
            initialized_notification = {
                "jsonrpc": "2.0",
                "method": "notifications/initialized"
            }
            await self._write_message(initialized_notification)
            
            # List tools
            await self._list_tools()
            
            self._initialized = True
            logger.info(f"✅ MCP initialized with {len(self._tools)} tools")
        except Exception as e:
            logger.error(f"❌ Initialize failed: {e}")
            raise
    
    async def _list_tools(self) -> None:
        """List available tools from the MCP server"""
        try:
            list_tools_request = {
                "jsonrpc": "2.0",
                "id": self._next_request_id(),
                "method": "tools/list",
                "params": {}
            }
            
            response = await self._send_request(list_tools_request)
            
            if "error" in response:
                raise Exception(f"List tools failed: {response['error']}")
            
            self._tools = response.get("result", {}).get("tools", [])
            logger.info(f"✅ Discovered {len(self._tools)} tools")
        except Exception as e:
            logger.error(f"❌ Failed to list tools: {e}")
            self._tools = []
    
    async def _send_request(self, request: Dict[str, Any]) -> Dict[str, Any]:
        """Send a request and wait for response"""
        async with self._lock:
            await self._write_message(request)
            return await self._read_message()
    
    async def _write_message(self, message: Dict[str, Any]) -> None:
        """Write a JSON-RPC message to the process stdin"""
        if not self.process or not self.process.stdin:
            raise Exception("Process not started or stdin not available")
        
        message_json = json.dumps(message)
        logger.debug(f"→ Sending: {message_json[:200]}")
        
        self.process.stdin.write(f"{message_json}\n".encode())
        await self.process.stdin.drain()
    
    async def _read_message(self) -> Dict[str, Any]:
        """Read a JSON-RPC message from the process stdout.
        
        Correctly handles JSON-RPC newline-delimited format where multiple
        complete JSON objects may appear in the stream. Each complete JSON
        object is on its own line. This method reads exactly ONE complete
        JSON object (up to and including the newline).
        
        GitHub MCP can:
        - Send responses with notifications in same stream
        - Return very large JSON responses (>10MB)
        - Mix multiple message types
        """
        if not self.process or not self.process.stdout:
            raise Exception("Process not started or stdout not available")
        
        # Read until we find a complete JSON line (ends with \n)
        # Use a simple state machine to track JSON parsing
        chunks = []
        buffer = b''
        
        while True:
            # Read chunk by chunk
            chunk = await self.process.stdout.read(8192)  # Read 8KB at a time
            
            if not chunk:
                # Process closed stdout
                if buffer.strip():
                    # Try to parse remaining buffer
                    try:
                        return json.loads(buffer.decode().strip())
                    except json.JSONDecodeError:
                        raise Exception("Process closed stdout before sending complete JSON response")
                raise Exception("Process closed stdout before sending response")
            
            buffer += chunk
            
            # Look for newline-delimited JSON
            # In JSON-RPC, each message is complete when we have a full object ending in \n
            lines = buffer.split(b'\n')
            
            # All complete lines except the last (which may be incomplete)
            for line in lines[:-1]:
                if line.strip():  # Skip empty lines
                    try:
                        message_json = line.decode().strip()
                        logger.debug(f"← Received: {message_json[:200]}... (total {len(message_json)} bytes)")
                        return json.loads(message_json)
                    except json.JSONDecodeError as e:
                        logger.error(f"❌ Failed to parse JSON message: {line[:100].decode(errors='ignore')}... Error: {e}")
                        raise Exception(f"Invalid JSON in stream: {e}")
            
            # Keep the incomplete last part for next iteration
            buffer = lines[-1]
    
    async def call_tool(self, tool_name: str, arguments: Dict[str, Any]) -> Dict[str, Any]:
        """Call a tool on the MCP server"""
        if not self._initialized:
            raise Exception("Client not initialized")
        
        try:
            call_tool_request = {
                "jsonrpc": "2.0",
                "id": self._next_request_id(),
                "method": "tools/call",
                "params": {
                    "name": tool_name,
                    "arguments": arguments
                }
            }
            
            response = await self._send_request(call_tool_request)
            
            if "error" in response:
                error_info = response['error']
                error_msg = error_info.get('message', str(error_info)) if isinstance(error_info, dict) else str(error_info)
                logger.error(f"❌ Tool call failed: {error_msg}")
                logger.debug(f"   Full error: {error_info}")
                return {
                    "content": [{"type": "text", "text": f"Error: {error_msg}"}],
                    "isError": True
                }
            
            result = response.get("result", {})
            # Log the full result for debugging
            logger.debug(f"📋 Tool '{tool_name}' result: {json.dumps(result)[:500]}")
            
            # Check if result contains error information
            if isinstance(result, dict):
                content = result.get("content", [])
                if content and isinstance(content, list):
                    for item in content:
                        if isinstance(item, dict):
                            text = item.get("text", "")
                            if isinstance(text, str) and ("error" in text.lower() or "failed" in text.lower()):
                                logger.warning(f"⚠️ Tool '{tool_name}' may have failed: {text[:200]}")
            
            logger.info(f"✅ Tool '{tool_name}' executed successfully")
            return result
        except Exception as e:
            logger.error(f"❌ Error calling tool '{tool_name}': {e}")
            return {
                "content": [{"type": "text", "text": f"Error: {str(e)}"}],
                "isError": True
            }
    
    def get_tools(self) -> List[Dict[str, Any]]:
        """Get the list of available tools"""
        return self._tools
    
    async def stop(self) -> None:
        """Stop the MCP server subprocess"""
        # Fase 3.4: Cancel health monitoring
        if self._health_check_task:
            self._health_check_task.cancel()
            try:
                await self._health_check_task
            except asyncio.CancelledError:
                pass
        
        if not self.process:
            return
        
        try:
            logger.info("Stopping MCP server...")
            self.process.terminate()
            await asyncio.wait_for(self.process.wait(), timeout=5.0)
            logger.info("✅ MCP server stopped")
        except asyncio.TimeoutError:
            logger.warning("⚠️ Process didn't stop gracefully, killing...")
            self.process.kill()
            await self.process.wait()
        except Exception as e:
            logger.error(f"❌ Error stopping process: {e}")
        finally:
            self.process = None
            self._initialized = False
            proxy_subprocess_status.set(0)  # 0 = down
    
    def _next_request_id(self) -> int:
        """Get next request ID"""
        self._request_id += 1
        return self._request_id
    
    # ========================================
    # Fase 3.4: Health Monitoring & Auto-Restart
    # ========================================
    
    async def _health_monitor(self) -> None:
        """Monitor subprocess health and restart if needed.
        
        This background task runs every 30 seconds to check if the
        subprocess is still alive. If it crashed, attempts to restart it.
        
        Also monitors for communication errors (parsing failures) which
        indicate corruption and trigger automatic restart.
        """
        logger.info("🔍 Health monitor started")
        consecutive_errors = 0
        
        while True:
            try:
                await asyncio.sleep(30)  # Check every 30 seconds
                
                # Check if process is still alive
                if not self.process or self.process.returncode is not None:
                    # Process has died
                    logger.error(
                        f"❌ MCP subprocess died unexpectedly! "
                        f"Return code: {self.process.returncode if self.process else 'N/A'}"
                    )
                    proxy_subprocess_status.set(0)  # 0 = down
                    consecutive_errors = 0
                    
                    # Attempt restart
                    await self._auto_restart()
                else:
                    # Process is alive, try a health ping
                    try:
                        # Simple ping: list tools (lightweight operation)
                        await asyncio.wait_for(
                            self._list_tools(),
                            timeout=10.0
                        )
                        self._last_health_check = asyncio.get_event_loop().time()
                        proxy_subprocess_status.set(1)  # 1 = running
                        consecutive_errors = 0  # Reset error counter
                        logger.debug("✅ Health check passed")
                    except asyncio.TimeoutError:
                        logger.warning("⚠️ Health check timeout - process may be stuck")
                        consecutive_errors += 1
                        if consecutive_errors >= 3:
                            logger.error(f"❌ 3 consecutive timeouts detected. Restarting...")
                            await self._auto_restart()
                            consecutive_errors = 0
                    except json.JSONDecodeError as e:
                        logger.error(f"❌ JSON parsing error (stdio corruption): {e}")
                        consecutive_errors += 1
                        if consecutive_errors >= 2:
                            logger.error(f"❌ Multiple parsing errors detected. Restarting due to corruption...")
                            await self._auto_restart()
                            consecutive_errors = 0
                    except Exception as e:
                        logger.warning(f"⚠️ Health check failed: {e}")
                        consecutive_errors += 1
                        if consecutive_errors >= 3:
                            logger.error(f"❌ Multiple failures detected. Restarting...")
                            await self._auto_restart()
                            consecutive_errors = 0
            
            except asyncio.CancelledError:
                logger.info("🛑 Health monitor stopped")
                raise
            except Exception as e:
                logger.error(f"❌ Health monitor error: {e}")
    
    async def _auto_restart(self) -> None:
        """Automatically restart the subprocess if it crashed.
        
        Attempts to restart up to _max_restart_attempts times.
        Uses exponential backoff between attempts.
        """
        if self._restart_count >= self._max_restart_attempts:
            logger.error(
                f"❌ Max restart attempts ({self._max_restart_attempts}) reached. "
                f"Giving up. Manual intervention required."
            )
            return
        
        self._restart_count += 1
        backoff = min(2 ** self._restart_count, 60)  # Cap at 60 seconds
        
        logger.warning(
            f"🔄 Attempting to restart MCP subprocess "
            f"(attempt {self._restart_count}/{self._max_restart_attempts}) "
            f"after {backoff}s..."
        )
        
        await asyncio.sleep(backoff)
        
        try:
            # Clean up old process
            self.process = None
            self._initialized = False
            
            # Start new process
            await self.start()
            
            # Success!
            logger.info(f"✅ MCP subprocess restarted successfully (attempt {self._restart_count})")
            proxy_subprocess_restarts_total.inc()
            
            # Reset restart count after successful restart
            # Wait a bit before resetting to avoid immediate reset on flapping
            await asyncio.sleep(60)
            if self.process and self.process.returncode is None:
                self._restart_count = 0  # Reset after 60s of stable operation
                logger.info("✅ Subprocess stable, reset restart count")
        
        except Exception as e:
            logger.error(f"❌ Auto-restart failed: {e}")
            proxy_subprocess_status.set(0)  # 0 = down
            # Will retry on next health check cycle
    
    def is_healthy(self) -> bool:
        """Check if subprocess is healthy.
        
        Returns:
            True if process is running and initialized, False otherwise
        """
        if not self.process or self.process.returncode is not None:
            return False
        
        if not self._initialized:
            return False
        
        return True
    
    @property
    def restart_count(self) -> int:
        """Get number of restarts since startup."""
        return self._restart_count


# ============================================================================
# Global MCP Client Instance
# ============================================================================

mcp_client: Optional[MCPStdioClient] = None


# ============================================================================
# FastAPI Lifespan
# ============================================================================

async def get_github_token_from_vault() -> Optional[str]:
    """Obtiene el token de GitHub desde el vault de credenciales.
    
    Intenta obtener credenciales globales (sin project_id ni user_id).
    
    Returns:
        Token de GitHub si se encuentra, None en caso contrario
    """
    vault_service_url = os.getenv("VAULT_SERVICE_URL", "http://credentials-vault-service:8210")
    
    try:
        async with httpx.AsyncClient(timeout=5.0) as client:
            # Intentar obtener credenciales globales de GitHub
            response = await client.get(
                f"{vault_service_url}/v1/mcp/resolve",
                params={"type": "github"}
            )
            
            if response.status_code == 200:
                data = response.json()
                # El token puede estar en personal_token o api_token
                token = data.get("personal_token") or data.get("api_token")
                if token:
                    logger.info("✅ GitHub token obtenido desde vault")
                    return token
            elif response.status_code == 404:
                logger.debug("No se encontraron credenciales de GitHub en vault (globales)")
            else:
                logger.warning(f"Error al obtener credenciales del vault: {response.status_code}")
    except httpx.RequestError as e:
        logger.debug(f"No se pudo conectar al vault service: {e}")
    except Exception as e:
        logger.warning(f"Error inesperado al obtener token del vault: {e}")
    
    return None


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Manage the lifecycle of the MCP client"""
    global mcp_client
    
    # Startup
    logger.info("🚀 MCP Proxy starting...")
    
    # Intentar obtener token del vault primero
    github_token = await get_github_token_from_vault()
    
    # Fallback a variable de entorno si no se encontró en vault
    if not github_token:
        github_token = os.getenv("GITHUB_PERSONAL_ACCESS_TOKEN")
        if github_token:
            logger.info("✅ GitHub token obtenido desde variable de entorno (fallback)")
    
    # GitHub token es OPCIONAL - si no existe, el servicio sigue funcionando pero sin GitHub tools
    mcp_client = None
    if github_token:
        # Configure MCP server command
        command = ["/server/github-mcp-server", "stdio"]
        # IMPORTANT: Set READ_ONLY to 0 to enable write operations (create, push, etc.)
        # This enables all 49 tools including create_branch, create_repository, push_files
        env = {
            "GITHUB_PERSONAL_ACCESS_TOKEN": github_token,
            "GITHUB_READ_ONLY": "0"  # Force write mode to enable all tools
        }
        logger.info(f"🔧 GitHub MCP Server config: READ_ONLY=0 (write mode enabled - all 49 tools available)")
        
        # Start MCP client
        mcp_client = MCPStdioClient(command, env)
        
        try:
            await mcp_client.start()
            logger.info(f"✅ MCP Proxy ready with {len(mcp_client.get_tools())} tools")
        except Exception as e:
            logger.error(f"❌ Failed to start MCP client: {e}")
            logger.warning("⚠️  Continuando sin GitHub tools")
            mcp_client = None
    else:
        logger.warning("⚠️  GITHUB_PERSONAL_ACCESS_TOKEN no encontrado - GitHub tools no disponibles")
        logger.info("✅ MCP Proxy ready (en modo sin GitHub)")
    
    yield
    
    # Shutdown
    logger.info("🛑 MCP Proxy shutting down...")
    if mcp_client:
        await mcp_client.stop()


# ============================================================================
# FastAPI App
# ============================================================================

app = FastAPI(
    title="MCP Proxy - stdio to HTTP Bridge",
    version="1.0.0",
    description="Bridge between HTTP and stdio-based MCP servers",
    lifespan=lifespan
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ============================================================================
# HTTP Endpoints
# ============================================================================

@app.get("/health")
async def health() -> Dict[str, Any]:
    """Health check endpoint
    
    Fase 3.4: Enhanced to check subprocess health and return 503 if down.
    """
    if not mcp_client or not mcp_client.is_healthy():
        # Subprocess is down or not initialized
        status_code = 503
        return_data = {
            "status": "unhealthy",
            "mcp_initialized": mcp_client._initialized if mcp_client else False,
            "process_alive": (
                mcp_client.process and 
                mcp_client.process.returncode is None
            ) if mcp_client else False,
            "tools_count": len(mcp_client.get_tools()) if mcp_client else 0,
            "restart_count": mcp_client.restart_count if mcp_client else 0
        }
        raise HTTPException(status_code=status_code, detail=return_data)
    
    return {
        "status": "healthy",
        "mcp_initialized": mcp_client._initialized,
        "process_alive": mcp_client.process.returncode is None,
        "tools_count": len(mcp_client.get_tools()),
        "restart_count": mcp_client.restart_count
    }


@app.get("/diagnostics")
async def diagnostics() -> Dict[str, Any]:
    """Get diagnostic information about MCP proxy status and issues.
    
    Useful for debugging stdio communication problems, corruption, etc.
    """
    if not mcp_client:
        return {"error": "MCP client not initialized"}
    
    diagnostics_info = {
        "timestamp": asyncio.get_event_loop().time(),
        "process": {
            "alive": mcp_client.process.returncode is None if mcp_client.process else False,
            "return_code": mcp_client.process.returncode if mcp_client.process else None,
            "pid": mcp_client.process.pid if mcp_client.process else None
        },
        "mcp": {
            "initialized": mcp_client._initialized,
            "tools_count": len(mcp_client.get_tools()),
            "request_id": mcp_client._request_id
        },
        "health": {
            "restart_count": mcp_client._restart_count,
            "max_restart_attempts": mcp_client._max_restart_attempts,
            "last_health_check": mcp_client._last_health_check,
            "status": "healthy" if mcp_client.is_healthy() else "unhealthy"
        },
        "recommendations": []
    }
    
    # Add recommendations based on status
    if not diagnostics_info["process"]["alive"]:
        diagnostics_info["recommendations"].append(
            "Process is not alive. Manual restart recommended: docker compose restart mcp-proxy"
        )
    
    if mcp_client._restart_count > 0:
        diagnostics_info["recommendations"].append(
            f"Process has restarted {mcp_client._restart_count} times. "
            "Check GitHub MCP server logs for errors."
        )
    
    if not mcp_client._initialized:
        diagnostics_info["recommendations"].append(
            "MCP not initialized. This may indicate stdio communication issues."
        )
    
    if diagnostics_info["mcp"]["tools_count"] == 0:
        diagnostics_info["recommendations"].append(
            "No tools available. This could indicate:"
            " 1) MCP server failed to start, 2) stdio corruption, 3) timeout during tool listing"
        )
    
    return diagnostics_info


@app.get("/metrics")
async def metrics():
    """Prometheus metrics endpoint"""
    return Response(
        content=generate_latest(),
        media_type="text/plain"
    )


@app.get("/mcp/tools")
async def list_tools() -> Dict[str, Any]:
    """List available MCP tools"""
    if not mcp_client:
        raise HTTPException(status_code=503, detail="MCP client not initialized")
    
    tools = mcp_client.get_tools()
    
    # Convert to our standard format
    tools_formatted = []
    for tool in tools:
        tools_formatted.append({
            "name": tool.get("name", ""),
            "description": tool.get("description", ""),
            "parameters": tool.get("inputSchema", {})
        })
    
    return {"tools": tools_formatted}


@app.post("/mcp/tools/call", response_model=MCPCallToolResponse)
async def call_tool(request: MCPCallToolRequest) -> MCPCallToolResponse:
    """Call an MCP tool"""
    if not mcp_client:
        raise HTTPException(status_code=503, detail="MCP client not initialized")
    
    import time
    start_time = time.time()
    
    try:
        result = await mcp_client.call_tool(request.name, request.arguments)
        duration = time.time() - start_time
        
        # Record metrics
        status = "error" if result.get("isError", False) else "success"
        proxy_requests_total.labels(method=request.name, status=status).inc()
        proxy_request_duration.labels(method=request.name).observe(duration)
        
        return MCPCallToolResponse(
            content=result.get("content", []),
            isError=result.get("isError", False)
        )
    except Exception as e:
        duration = time.time() - start_time
        
        # Record error metrics
        proxy_requests_total.labels(method=request.name, status="error").inc()
        proxy_request_duration.labels(method=request.name).observe(duration)
        
        logger.error(f"❌ Error calling tool: {e}")
        raise HTTPException(status_code=500, detail=str(e))


# ============================================================================
# Main
# ============================================================================

if __name__ == "__main__":
    import uvicorn
    uvicorn.run("app.main:app", host="0.0.0.0", port=8002, reload=True)

