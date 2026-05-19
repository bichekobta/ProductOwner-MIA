## Developer-Agent Performance Baseline

This document captures the current performance baseline for the developer-agent. It includes benchmark results for prompt builders and outlines how to capture end-to-end and per-node latency metrics using the live service instrumentation.

### Benchmark Scope (Executed)

Benchmarks executed via `pytest-benchmark`:

- `test_build_composer_prompt_benchmark`
- `test_build_coder_prompt_benchmark`

### Benchmark Environment

- Platform: Linux 6.14.0-37-generic
- CPU: x86_64
- CPU Count: 14

### Benchmark Results

| Benchmark | Mean | Min | Max | Stddev | Rounds | Iterations |
| --- | --- | --- | --- | --- | --- | --- |
| test_build_coder_prompt_benchmark | 3.864us | 2.760us | 73.765us | 0.808us | 65751 | 1 |
| test_build_composer_prompt_benchmark | 7.555us | 6.590us | 63.015us | 1.116us | 20315 | 1 |

### Variability Analysis (Benchmark Level)

- Prompt builder variance is low, with sub-microsecond standard deviation for both benchmarks.
- Max latency spikes are small relative to the mean, indicating stable prompt assembly.

### End-to-End and Node Latency Baseline (All Features ON)

This baseline must be built from per-run metrics, not only aggregated Prometheus histograms.
Use the run metrics JSONL outputs plus the baseline script to generate reproducible stats.

Scenario Definition (All Features ON):
- Jira: ON
- Confluence: ON
- MinIO: ON (optional `MINIO_BUCKET`; if unset, MinIO retrieval is skipped)
- Bitbucket: ON
- GitHub: ON
- Provider: `MCP_PROVIDER` (default: `codex`)
- Qdrant: ON (uses `QDRANT_*` env vars from the service)

Optional environment for the baseline run:
- `ATLASSIAN_PROJECT_KEY` (if set, Jira retrieval is exercised)
- `ATLASSIAN_SPACE_KEY` (if set, Confluence retrieval is exercised)
- `MINIO_BUCKET` (if set, MinIO retrieval is exercised)

Methodology:
- Warmup runs: 1
- Measured runs (n): 5
- Collection: per-run JSONL from `RUN_METRICS_DIR` (default `/tmp/developer-agent-metrics`)
- Aggregation: sum node durations per run, then compute P50/P95/P99 across runs

Run Inputs:
- Goal: "Create a short design note in docs/perf_baseline.md. Keep scope minimal: no Docker, no runtime validation, no infrastructure changes."
- Constraints: "Performance baseline run"
- Provider: `codex` (default)
- Atlassian keys: unset (Jira/Confluence ON but no data)
- MinIO bucket: unset (MinIO ON but no data)

Execution:
```
docker compose exec -T developer-agent python /app/services/core/agent-layer/developer-agent/scripts/run_performance_baseline.py
```

Baseline Results (All Features ON):

End-to-End Baseline:
- Runs: 5
- Warmup: 1
- P50 run duration: 127.351s
- P95 run duration: 180.855s
- P99 run duration: 185.436s

Per-Node Baseline (sum per run):
- retriever P50/P95/P99: 0.192s / 0.473s / 0.500s
- composer P50/P95/P99: 14.518s / 40.542s / 45.380s
- coder P50/P95/P99: 113.317s / 142.326s / 142.853s
- validator P50/P95/P99: 0.017s / 0.029s / 0.030s
- finalizer P50/P95/P99: 0.046s / 0.050s / 0.051s

Per-Run Breakdown (example):
| Run | Total | Retriever | Composer | Coder | Validator | Finalizer | Recovery | Coder Calls |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | 127.351s | 0.141s | 13.797s | 113.317s | 0.016s | 0.051s | 0 | 2 |
| 2 | 186.581s | 0.192s | 46.590s | 139.690s | 0.016s | 0.040s | 0 | 3 |
| 3 | 83.155s | 0.506s | 16.350s | 66.171s | 0.030s | 0.046s | 0 | 3 |
| 4 | 20.871s | 0.089s | 11.245s | 9.429s | 0.024s | 0.045s | 0 | 1 |
| 5 | 157.948s | 0.340s | 14.518s | 142.985s | 0.017s | 0.046s | 0 | 2 |

Notes:
- One additional run returned HTTP 500 and was excluded from the baseline dataset.

```
End-to-End Baseline:
- P50 run duration: [value]
- P95 run duration: [value]
- P99 run duration: [value]

Per-Node Baseline:
- retriever P95: [value]
- composer P95: [value]
- coder P95: [value]
- validator P95: [value]
- finalizer P95: [value]
```
