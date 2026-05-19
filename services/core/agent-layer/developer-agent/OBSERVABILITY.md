## Developer-Agent Observability

This document describes the instrumentation implemented inside the developer-agent service, including the Prometheus metrics exposed under `/metrics` and the events emitted to the REST API sink.

### Metrics Overview

The developer-agent exposes the following Prometheus metrics:

- `developer_agent_http_request_duration_seconds` (histogram): HTTP request latency by `method`, `path`, `status`
- `developer_agent_http_requests_total` (counter): HTTP request count by `method`, `path`, `status`
- `developer_agent_run_duration_seconds` (histogram): end-to-end execution time for a run by `status`
- `developer_agent_node_duration_seconds` (histogram): per-node execution time by `node`, `status`
- `developer_agent_external_call_duration_seconds` (histogram): external call durations by `service`, `operation`, `status`
- `developer_agent_recovery_attempts_total` (counter): recovery attempts by `status`
- `llm_tokens_total`, `llm_cost_total`, `llm_requests_total`: token and cost metrics (registered in `app.main`)

### Node Timing Coverage

Node duration metrics are recorded for:

- `retriever`
- `composer`
- `coder`
- `validator`
- `finalizer`

Node duration is captured once per node invocation. Errors are recorded with `status="error"`.

### External Call Timing Coverage

External calls are tracked with:

- `service="embeddings"`, `operation="embed_text"`
- `service="qdrant"`, `operation="semantic_search"`
- `service="jira"`, `operation="get_jira_tasks"`
- `service="confluence"`, `operation="get_confluence_docs"`
- `service="minio"`, `operation="fetch_project_documents"`
- `service="llm_gateway"`, `operation="composer_plan"`
- `service="llm_gateway"`, `operation="coder_exec"`
- `service="codex"`, `operation="exec"`

### Event Emission

Progress events are sent to the REST API event sink:

- Configured via `EVENT_SINK_URL`
- Payload includes `agent`, `event`, `thread_id`, `session_id`, and `data`
- Emission is best-effort; failures are ignored to prevent blocking

### Example Prometheus Queries

- P95 node duration for the coder:
  ```
  histogram_quantile(0.95, sum(rate(developer_agent_node_duration_seconds_bucket{node="coder"}[5m])) by (le))
  ```
- External call latency for LLM Gateway:
  ```
  histogram_quantile(0.95, sum(rate(developer_agent_external_call_duration_seconds_bucket{service="llm_gateway"}[5m])) by (le))
  ```
- Run latency P95:
  ```
  histogram_quantile(0.95, sum(rate(developer_agent_run_duration_seconds_bucket[5m])) by (le))
  ```

### Operational Notes

- `/metrics` is available on the developer-agent service port.
- For high-cardinality risk, `path` labels are kept to a small set of known endpoints.
- Benchmark results are stored as JSON and can be converted to Markdown using the reporting script in `scripts/benchmark_report.py`.
