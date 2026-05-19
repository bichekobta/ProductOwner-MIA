"""Prometheus metrics for developer-agent execution and performance."""

from __future__ import annotations

from prometheus_client import Counter, Histogram, REGISTRY

_DURATION_BUCKETS_SECONDS = (
    0.05,
    0.1,
    0.25,
    0.5,
    1.0,
    2.5,
    5.0,
    10.0,
    20.0,
    30.0,
    60.0,
    120.0,
    300.0,
    600.0,
)

HTTP_REQUEST_DURATION_SECONDS = Histogram(
    "developer_agent_http_request_duration_seconds",
    "HTTP request duration for developer-agent endpoints",
    ["method", "path", "status"],
    registry=REGISTRY,
)

HTTP_REQUESTS_TOTAL = Counter(
    "developer_agent_http_requests_total",
    "Total HTTP requests handled by developer-agent",
    ["method", "path", "status"],
    registry=REGISTRY,
)

RUN_DURATION_SECONDS = Histogram(
    "developer_agent_run_duration_seconds",
    "Total execution time for a developer-agent run",
    ["status"],
    registry=REGISTRY,
    buckets=_DURATION_BUCKETS_SECONDS,
)

NODE_DURATION_SECONDS = Histogram(
    "developer_agent_node_duration_seconds",
    "Execution time per LangGraph node",
    ["node", "status"],
    registry=REGISTRY,
    buckets=_DURATION_BUCKETS_SECONDS,
)

EXTERNAL_CALL_DURATION_SECONDS = Histogram(
    "developer_agent_external_call_duration_seconds",
    "Duration of external calls made by developer-agent",
    ["service", "operation", "status"],
    registry=REGISTRY,
    buckets=_DURATION_BUCKETS_SECONDS,
)

RECOVERY_ATTEMPTS_TOTAL = Counter(
    "developer_agent_recovery_attempts_total",
    "Total recovery attempts triggered by validator",
    ["status"],
    registry=REGISTRY,
)


def observe_http_request(method: str, path: str, status: str, duration: float) -> None:
    """Record HTTP request duration and count."""
    labels = {"method": method, "path": path, "status": status}
    HTTP_REQUEST_DURATION_SECONDS.labels(**labels).observe(duration)
    HTTP_REQUESTS_TOTAL.labels(**labels).inc()


def observe_run_duration(duration: float, success: bool) -> None:
    """Record total run duration."""
    status = "success" if success else "error"
    RUN_DURATION_SECONDS.labels(status=status).observe(duration)


def observe_node_duration(node: str, duration: float, success: bool) -> None:
    """Record node execution duration."""
    status = "success" if success else "error"
    NODE_DURATION_SECONDS.labels(node=node, status=status).observe(duration)


def observe_external_call(
    service: str,
    operation: str,
    duration: float,
    success: bool,
) -> None:
    """Record external call duration."""
    status = "success" if success else "error"
    EXTERNAL_CALL_DURATION_SECONDS.labels(
        service=service, operation=operation, status=status
    ).observe(duration)


def increment_recovery_attempts(success: bool) -> None:
    """Record a recovery attempt."""
    status = "success" if success else "error"
    RECOVERY_ATTEMPTS_TOTAL.labels(status=status).inc()
