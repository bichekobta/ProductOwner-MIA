"""Owner agent microservice implementing conversational workflow."""

from __future__ import annotations

import logging

from fastapi import FastAPI
from starlette.routing import Route
from starlette.responses import Response as StarletteResponse

# Setup Prometheus metrics BEFORE creating the app
from prometheus_client import generate_latest, REGISTRY, Counter, Gauge

# Define token tracking metrics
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
except ValueError:
    pass

async def _metrics(request):
    """Prometheus metrics endpoint."""
    return StarletteResponse(generate_latest(REGISTRY), media_type="text/plain; version=0.0.4")

# Create app with metrics route
routes = [Route("/metrics", _metrics), Route("/metrics/", _metrics)]

app = FastAPI(title="IA-Factory Owner Agent", version="v1", routes=routes)

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Register routers
from .routers import conversation, health

app.include_router(health.router)
app.include_router(conversation.router)
