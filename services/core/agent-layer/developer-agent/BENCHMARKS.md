## Developer-Agent Benchmarks

This document describes how to execute benchmarks and produce reports for the developer-agent service.

### Requirements

- `pytest-benchmark` installed in the developer-agent container.
- Developer-agent service running via Docker Compose.

### Run Benchmarks

From the repository root:
```
make dev-agent-benchmark
```

This generates:
- `/app/.artifacts/benchmark.json` inside the container

### Generate a Report

```
make dev-agent-benchmark-report
```

Output:
- `/app/.artifacts/benchmark_report.md`

### Benchmark Scope

Benchmarks are focused on:

- Prompt builder latency
- Fast-path orchestration utilities

### Baseline and Regression Checks

- Save the JSON output for each release.
- Compare with previous baselines using `pytest-benchmark` compare tooling:
  ```
  docker compose exec developer-agent pytest tests/benchmarks -v --benchmark-only --benchmark-compare
  ```

### Notes

- Benchmarks avoid external calls to keep results deterministic.
- Use a consistent machine or CI runner for baseline comparison.
