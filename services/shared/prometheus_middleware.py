"""
Prometheus Metrics Middleware for FastAPI
Automatically exposes /metrics endpoint for Prometheus scraping
"""

from fastapi import FastAPI
from prometheus_client import make_wsgi_app, CollectorRegistry, REGISTRY
from fastapi.responses import Response
from starlette.middleware.wsgi import WSGIMiddleware
from typing import Callable


def setup_prometheus_metrics(app: FastAPI, registry: CollectorRegistry = REGISTRY) -> None:
    """
    Set up Prometheus metrics exposure for a FastAPI application.
    
    This adds:
    1. /metrics endpoint for Prometheus scraping
    2. Prometheus default metrics (requests, duration, etc.)
    
    Usage in main.py:
        from fastapi import FastAPI
        from shared.prometheus_middleware import setup_prometheus_metrics
        
        app = FastAPI()
        setup_prometheus_metrics(app)
        
        # Now you have /metrics endpoint ready!
    
    Args:
        app: FastAPI application instance
        registry: Prometheus CollectorRegistry (optional)
    """
    
    # Create WSGI app for metrics
    metrics_wsgi_app = make_wsgi_app(registry=registry)
    
    # Mount /metrics endpoint
    app.mount("/metrics", WSGIMiddleware(metrics_wsgi_app))


def create_metrics_endpoint(registry: CollectorRegistry = REGISTRY) -> Callable:
    """
    Create a manual /metrics endpoint handler (alternative approach).
    
    Usage:
        from fastapi import FastAPI
        from shared.prometheus_middleware import create_metrics_endpoint
        
        app = FastAPI()
        metrics_handler = create_metrics_endpoint()
        
        @app.get("/metrics")
        async def metrics():
            return metrics_handler()
    
    Args:
        registry: Prometheus CollectorRegistry
        
    Returns:
        Callable that returns metrics in Prometheus text format
    """
    from prometheus_client import generate_latest
    
    def metrics_handler() -> Response:
        from prometheus_client import CONTENT_TYPE_LATEST
        metrics_data = generate_latest(registry)
        return Response(
            content=metrics_data,
            media_type=CONTENT_TYPE_LATEST
        )
    
    return metrics_handler


# Convenience function for typical FastAPI setup
def enable_prometheus_metrics(app: FastAPI) -> None:
    """
    One-liner to enable Prometheus metrics on a FastAPI app.
    
    Usage:
        from fastapi import FastAPI
        from shared.prometheus_middleware import enable_prometheus_metrics
        
        app = FastAPI()
        enable_prometheus_metrics(app)  # That's it!
    
    Args:
        app: FastAPI application instance
    """
    setup_prometheus_metrics(app)
