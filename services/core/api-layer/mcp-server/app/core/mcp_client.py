"""Client for connecting to external MCP servers.

This module provides the ExternalMCPClient class for communicating
with MCP servers running in separate processes/containers.

Fase 3: Enhanced with Circuit Breaker, Retry Logic, and Connection Pooling.
"""

import logging
import httpx
from typing import Any, Dict, List, Optional
from pybreaker import CircuitBreaker, CircuitBreakerError
from tenacity import (
    retry,
    stop_after_attempt,
    wait_exponential,
    retry_if_exception_type,
    before_sleep_log,
    after_log
)
from prometheus_client import Gauge, Counter

logger = logging.getLogger(__name__)


# ============================================
# PROMETHEUS METRICS (Fase 3)
# ============================================

# Circuit breaker state (0=closed, 1=open, 2=half_open)
circuit_breaker_state = Gauge(
    'mcp_circuit_breaker_state',
    'Circuit breaker state (0=closed, 1=open, 2=half_open)',
    ['target']
)

# Circuit breaker opens counter
circuit_breaker_opens_total = Counter(
    'mcp_circuit_breaker_opens_total',
    'Total number of circuit breaker opens',
    ['target']
)

# Retry attempts counter
retry_attempts_total = Counter(
    'mcp_retry_attempts_total',
    'Total number of retry attempts',
    ['target', 'attempt']
)


# ============================================
# CIRCUIT BREAKER CONFIGURATION (Fase 3.1)
# ============================================

def on_circuit_breaker_open(breaker, remaining):
    """Callback when circuit breaker opens."""
    logger.warning(
        f"🔴 Circuit breaker OPEN for {breaker.name}. "
        f"Cooldown: {remaining}s remaining"
    )
    circuit_breaker_opens_total.labels(target=breaker.name).inc()
    circuit_breaker_state.labels(target=breaker.name).set(1)  # OPEN


def on_circuit_breaker_close(breaker):
    """Callback when circuit breaker closes."""
    logger.info(f"🟢 Circuit breaker CLOSED for {breaker.name}")
    circuit_breaker_state.labels(target=breaker.name).set(0)  # CLOSED


def on_circuit_breaker_half_open(breaker):
    """Callback when circuit breaker enters half-open state."""
    logger.info(f"🟡 Circuit breaker HALF-OPEN for {breaker.name}")
    circuit_breaker_state.labels(target=breaker.name).set(2)  # HALF_OPEN


class ExternalMCPClient:
    """Client for connecting to external MCP servers.
    
    This client handles communication with MCP servers that run as
    separate services (e.g., GitHub MCP Server written in Go).
    
    Fase 3 Enhancements:
    - Circuit Breaker: Fails fast when server is down (5 consecutive failures → OPEN)
    - Retry Logic: Exponential backoff (1s, 2s, 4s) for transient errors
    - Connection Pooling: Reuses HTTP connections, max 100 connections
    
    Attributes:
        base_url: Base URL of the external MCP server
        timeout: Request timeout in seconds
        circuit_breaker: Circuit breaker instance for this client
        
    Example:
        client = ExternalMCPClient("http://github-mcp-server:8002")
        await client.connect()
        tools = await client.list_tools()
        result = await client.call_tool("github_list_repos", {"owner": "foo"})
        await client.disconnect()
    """
    
    def __init__(self, base_url: str, timeout: float = 30.0):
        """Initialize the MCP client.
        
        Args:
            base_url: Base URL of the MCP server (e.g., "http://localhost:8002")
            timeout: Request timeout in seconds (default: 30.0)
        """
        self.base_url = base_url.rstrip('/')
        self.timeout = timeout
        self._client: Optional[httpx.AsyncClient] = None
        self._connected = False
        
        # Fase 3.1: Circuit Breaker (5 failures → OPEN, 30s cooldown)
        breaker_name = f"mcp_{base_url.split('/')[-1]}"  # e.g., "mcp_localhost:8002"
        self.circuit_breaker = CircuitBreaker(
            fail_max=5,                 # 5 consecutive failures
            reset_timeout=30,           # 30 seconds cooldown (reset_timeout, not timeout_duration)
            name=breaker_name,
            listeners=[
                ('open', on_circuit_breaker_open),
                ('close', on_circuit_breaker_close),
                ('half_open', on_circuit_breaker_half_open)
            ]
        )
        
        # Initialize circuit breaker metric
        circuit_breaker_state.labels(target=breaker_name).set(0)  # CLOSED
        
        logger.debug(f"Initialized ExternalMCPClient for {base_url} with circuit breaker")
    
    async def connect(self) -> bool:
        """Establish connection with the external MCP server.
        
        Returns:
            True if connection successful, False otherwise
            
        Note:
            This method is idempotent - safe to call multiple times.
            Fase 3.3: Now uses connection pooling.
        """
        if self._connected and self._client:
            return True
            
        try:
            # Fase 3.3: Connection Pooling Configuration
            # Disable HTTP/2 if h2 package is not available
            try:
                import h2
                use_http2 = True
            except ImportError:
                logger.debug("h2 package not available, using HTTP/1.1")
                use_http2 = False
            
            self._client = httpx.AsyncClient(
                timeout=httpx.Timeout(
                    timeout=self.timeout,
                    connect=10.0,  # Connection timeout
                    read=120.0,    # Read timeout (GitHub searches can be slow)
                    write=30.0     # Write timeout
                ),
                limits=httpx.Limits(
                    max_keepalive_connections=20,  # Keep 20 connections alive
                    max_connections=100,           # Max 100 total connections
                    keepalive_expiry=30.0          # Keep connections for 30s
                ),
                follow_redirects=True,
                http2=use_http2  # Enable HTTP/2 only if h2 is available
            )
            
            # Health check
            response = await self._client.get(f"{self.base_url}/health")
            self._connected = response.status_code == 200
            
            if self._connected:
                logger.info(f"✅ Connected to external MCP: {self.base_url}")
            else:
                logger.error(f"❌ MCP server unhealthy: {self.base_url} (status: {response.status_code})")
            
            return self._connected
        except Exception as e:
            logger.error(f"❌ Failed to connect to {self.base_url}: {e}")
            self._connected = False
            return False
    
    async def list_tools(self) -> List[Dict[str, Any]]:
        """Get list of available tools from the external MCP server.
        
        Returns:
            List of tool definitions (each with name, description, parameters)
            Empty list if connection fails or no tools available
            
        Example:
            tools = await client.list_tools()
            # [{"name": "tool1", "description": "...", "parameters": [...]}, ...]
        """
        if not self._connected:
            connected = await self.connect()
            if not connected:
                logger.warning(f"⚠️ Cannot list tools - not connected to {self.base_url}")
                return []
        
        try:
            response = await self._client.get(f"{self.base_url}/mcp/tools")
            response.raise_for_status()
            data = response.json()
            tools = data.get("tools", [])
            logger.debug(f"📋 Listed {len(tools)} tools from {self.base_url}")
            return tools
        except Exception as e:
            logger.error(f"❌ Error listing tools from {self.base_url}: {e}")
            return []
    
    # Fase 3.2: Retry Logic with Exponential Backoff
    @retry(
        stop=stop_after_attempt(3),  # Max 3 attempts
        wait=wait_exponential(
            multiplier=1,  # Base: 1 second
            min=1,         # Min wait: 1s
            max=10         # Max wait: 10s
        ),  # Wait: 1s, 2s, 4s
        retry=retry_if_exception_type((
            httpx.TimeoutException,
            httpx.ConnectError,
            httpx.NetworkError,
            httpx.ReadTimeout
        )),
        before_sleep=before_sleep_log(logger, logging.WARNING),
        after=after_log(logger, logging.DEBUG),
        reraise=True
    )
    async def _http_request_with_retry(
        self,
        method: str,
        url: str,
        **kwargs
    ) -> httpx.Response:
        """Make HTTP request with automatic retry for transient errors.
        
        Fase 3.2: Retries only transient errors (timeouts, network errors).
        Does NOT retry 4xx client errors.
        
        Args:
            method: HTTP method (GET, POST, etc.)
            url: Request URL
            **kwargs: Additional request arguments
            
        Returns:
            HTTP response
            
        Raises:
            httpx.HTTPStatusError: For non-transient HTTP errors
            httpx.TimeoutException: After all retries exhausted
        """
        response = await self._client.request(method, url, **kwargs)
        
        # Retry for transient HTTP errors (502, 503, 504)
        if response.status_code in [502, 503, 504]:
            logger.warning(f"⚠️ Transient HTTP error {response.status_code}, will retry")
            response.raise_for_status()
        
        # Do NOT retry 4xx errors (client errors)
        if 400 <= response.status_code < 500:
            logger.error(f"❌ Client error {response.status_code}, will NOT retry")
            response.raise_for_status()
        
        return response
    
    async def call_tool(
        self, 
        tool_name: str, 
        arguments: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Execute a tool on the external MCP server.
        
        Fase 3: Protected by Circuit Breaker and Retry Logic.
        
        Args:
            tool_name: Name of the tool to execute
            arguments: Tool arguments as a dictionary
            
        Returns:
            Tool execution result (structure depends on tool)
            
        Raises:
            CircuitBreakerError: If circuit breaker is OPEN
            Exception: If tool execution fails after retries
            
        Example:
            result = await client.call_tool(
                "github_list_repos",
                {"owner": "octocat"}
            )
        """
        if not self._connected:
            connected = await self.connect()
            if not connected:
                raise RuntimeError(f"Cannot call tool - not connected to {self.base_url}")
        
        try:
            # Fase 3.1: Call through circuit breaker
            # pybreaker doesn't support asyncio natively, so we check state manually
            if self.circuit_breaker.current_state == "open":
                raise CircuitBreakerError("Circuit breaker is OPEN")
            
            # Call the internal method directly (circuit breaker state is checked above)
            try:
                result = await self._call_tool_internal(tool_name, arguments)
                # On success, reset circuit breaker failure count
                if self.circuit_breaker.current_state == "half_open":
                    self.circuit_breaker.close()
                return result
            except Exception as e:
                # On failure, record it in circuit breaker
                self.circuit_breaker.call(lambda: None)  # This will increment failure count
                raise
        except CircuitBreakerError:
            logger.error(
                f"🔴 Circuit breaker OPEN for {self.base_url}. "
                f"Tool '{tool_name}' call blocked."
            )
            raise RuntimeError(
                f"MCP server {self.base_url} temporarily unavailable (circuit breaker open). "
                f"Service will retry automatically in 30 seconds."
            )
    
    async def _call_tool_internal(
        self,
        tool_name: str,
        arguments: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Internal tool call implementation (called by circuit breaker).
        
        Args:
            tool_name: Name of the tool to execute
            arguments: Tool arguments as a dictionary
            
        Returns:
            Tool execution result
            
        Raises:
            Exception: If tool execution fails
        """
        try:
            payload = {
                "name": tool_name,
                "arguments": arguments
            }
            logger.debug(f"🔧 Calling tool '{tool_name}' on {self.base_url}")
            
            # Fase 3.2: Use retry-enabled HTTP request
            response = await self._http_request_with_retry(
                "POST",
                f"{self.base_url}/mcp/tools/call",
                json=payload
            )
            response.raise_for_status()
            result = response.json()
            
            logger.debug(f"✅ Tool '{tool_name}' executed successfully")
            return result
        except httpx.HTTPStatusError as e:
            logger.error(f"❌ HTTP error calling tool '{tool_name}': {e.response.status_code}")
            raise
        except Exception as e:
            logger.error(f"❌ Error calling tool '{tool_name}': {e}")
            raise
    
    async def disconnect(self) -> None:
        """Close connection with the external MCP server.
        
        Note:
            Always call this in shutdown hooks to cleanup resources.
            This method is idempotent - safe to call multiple times.
        """
        if self._client:
            await self._client.aclose()
            self._client = None
            self._connected = False
            logger.info(f"🔌 Disconnected from MCP: {self.base_url}")
    
    @property
    def is_connected(self) -> bool:
        """Check if client is currently connected.
        
        Returns:
            True if connected, False otherwise
        """
        return self._connected
    
    @property
    def circuit_breaker_status(self) -> str:
        """Get current circuit breaker state.
        
        Returns:
            "closed", "open", or "half_open"
        """
        return self.circuit_breaker.current_state
    
    def __repr__(self) -> str:
        """String representation of client."""
        status = "connected" if self._connected else "disconnected"
        cb_state = self.circuit_breaker_status
        return f"<ExternalMCPClient url={self.base_url!r} status={status} circuit_breaker={cb_state}>"
