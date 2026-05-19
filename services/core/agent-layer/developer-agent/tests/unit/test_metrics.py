"""Unit tests for developer-agent metrics helpers."""

from __future__ import annotations

from app.observability import metrics


def _get_sample(metric, names: list[str], labels: dict) -> float:
    for sample in metric.collect()[0].samples:
        if sample.name in names and sample.labels == labels:
            return float(sample.value)
    return 0.0


def test_observe_node_duration_increments_count():
    labels = {"node": "tester", "status": "success"}
    before = _get_sample(
        metrics.NODE_DURATION_SECONDS,
        ["developer_agent_node_duration_seconds_count"],
        labels,
    )
    metrics.observe_node_duration(node="tester", duration=0.01, success=True)
    after = _get_sample(
        metrics.NODE_DURATION_SECONDS,
        ["developer_agent_node_duration_seconds_count"],
        labels,
    )
    assert after == before + 1


def test_observe_external_call_increments_count():
    labels = {"service": "unit", "operation": "call", "status": "success"}
    before = _get_sample(
        metrics.EXTERNAL_CALL_DURATION_SECONDS,
        ["developer_agent_external_call_duration_seconds_count"],
        labels,
    )
    metrics.observe_external_call(
        service="unit",
        operation="call",
        duration=0.02,
        success=True,
    )
    after = _get_sample(
        metrics.EXTERNAL_CALL_DURATION_SECONDS,
        ["developer_agent_external_call_duration_seconds_count"],
        labels,
    )
    assert after == before + 1


def test_observe_http_request_increments_count():
    labels = {"method": "GET", "path": "/healthz", "status": "200"}
    before = _get_sample(
        metrics.HTTP_REQUESTS_TOTAL,
        ["developer_agent_http_requests_total", "developer_agent_http_requests_total_total"],
        labels,
    )
    metrics.observe_http_request(
        method="GET",
        path="/healthz",
        status="200",
        duration=0.005,
    )
    after = _get_sample(
        metrics.HTTP_REQUESTS_TOTAL,
        ["developer_agent_http_requests_total", "developer_agent_http_requests_total_total"],
        labels,
    )
    assert after == before + 1
