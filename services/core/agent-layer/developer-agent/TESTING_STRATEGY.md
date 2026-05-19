## Developer-Agent Testing Strategy

This strategy defines the test design, scopes, and execution guidance for the developer-agent service.

### Objectives

- Validate node behavior with deterministic inputs.
- Ensure orchestration paths (success, recovery, and failure) behave as expected.
- Protect performance-critical prompt generation and instrumentation logic.
- Provide repeatable benchmarks for regressions.

### Test Levels

1. Unit Tests
   - Focus: pure functions, prompt builders, metrics helpers, routers.
   - Examples: prompt construction, metrics counters, routing decisions.
   - Marker: `unit`

2. Integration Tests
   - Focus: LangGraph runner paths, validator recovery path, artifact handling.
   - External dependencies are stubbed or replaced with fixtures.
   - Marker: `integration`

3. Performance Benchmarks
   - Focus: prompt builder latency and fast-path functions.
   - Uses `pytest-benchmark` for repeatable measurements.
   - Marker: `benchmark`

### Coverage Targets

- Prompt builders: 100% of logic branches for warnings/flags.
- Graph routers: all decision branches.
- Validator recovery: both “recover” and “force completion” paths.

### Non-Goals

- Live calls to Qdrant, Jira, Confluence, or MinIO in unit test runs.
- Full system load testing (handled by external load test tools).

### Execution

Run all tests:
```
docker compose exec developer-agent pytest -v
```

Run only unit tests:
```
docker compose exec developer-agent pytest -m unit -v
```

Run only integration tests:
```
docker compose exec developer-agent pytest -m integration -v
```

Run benchmarks:
```
make dev-agent-benchmark
```

### CI Recommendations

- Unit tests on every commit.
- Integration tests on nightly or main branch.
- Benchmarks on main branch with historical comparison.

### Test Data and Fixtures

- Keep fixtures small and deterministic.
- Avoid any external HTTP by default.
- Use bounded lists and consistent file paths to stabilize prompt output size.
