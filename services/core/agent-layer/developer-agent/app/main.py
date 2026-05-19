"""Developer agent microservice with LangGraph orchestration and MCP integration.

Reorganized following owner-agent pattern for better maintainability.
"""

from __future__ import annotations

import logging
import os
import sys
import time

sys.path.append('/app/shared')

if os.getenv("ENABLE_DEBUGPY", "false").lower() == "true":
    import debugpy
    debug_port = int(os.getenv("DEBUGPY_PORT", "5683"))
    debugpy.listen(("0.0.0.0", debug_port))
    print(f"[DEVELOPER-AGENT] Debugpy listening on port {debug_port}")

from fastapi import FastAPI, Request
from fastapi.responses import Response

from app.config import LOG_LEVEL

from app.routers import health_router, agent_router
from app.observability.metrics import observe_http_request

logging.basicConfig(
    level=getattr(logging, LOG_LEVEL.upper(), logging.INFO),
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)

logger = logging.getLogger(__name__)

app = FastAPI(
    title="IA-Factory Developer Agent",
    version="v1",
    description="Developer agent with LangGraph orchestration for automated code generation"
)

from prometheus_client import generate_latest, REGISTRY, Counter, Gauge

try:
    llm_tokens_total = Counter(
        'llm_tokens_total',
        'Total LLM tokens consumed',
        ['model', 'agent', 'provider', 'token_type'],
        registry=REGISTRY
    )
    
    llm_cost_total = Gauge(
        'llm_cost_total',
        'Total LLM cost in USD',
        ['model', 'agent', 'provider'],
        registry=REGISTRY
    )
    
    llm_requests_total = Counter(
        'llm_requests_total',
        'Total LLM requests',
        ['model', 'agent', 'provider', 'status'],
        registry=REGISTRY
    )
    
    logger.info("[DEVELOPER-AGENT] Prometheus metrics registered")
except ValueError as e:
    logger.warning(f"[DEVELOPER-AGENT] Metrics already registered: {e}")


@app.get("/metrics")
async def metrics():
    """Expose Prometheus metrics for token tracking and costs."""
    return Response(generate_latest(REGISTRY), media_type="text/plain; version=0.0.4")


app.include_router(health_router)
app.include_router(agent_router)

logger.info("[DEVELOPER-AGENT] FastAPI app initialized with routers")

@app.middleware("http")
async def metrics_middleware(request: Request, call_next):
    """Capture basic HTTP metrics for developer-agent endpoints."""
    start_time = time.perf_counter()
    response = None
    status_code = "500"
    try:
        response = await call_next(request)
        status_code = str(response.status_code)
        return response
    finally:
        duration = time.perf_counter() - start_time
        observe_http_request(
            method=request.method,
            path=request.url.path,
            status=status_code,
            duration=duration,
        )


@app.on_event("startup")
async def startup_event():
    """Startup event handler."""
    logger.info("[DEVELOPER-AGENT] Starting Developer Agent microservice")
    logger.info(f"[DEVELOPER-AGENT] Log level: {LOG_LEVEL}")


@app.on_event("shutdown")
async def shutdown_event():
    """Shutdown event handler."""
    logger.info("[DEVELOPER-AGENT] Shutting down Developer Agent microservice")
