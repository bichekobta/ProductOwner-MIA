# Docker Benchmark & Functional Testing Suite

## Overview

Comprehensive Docker benchmarking and validation system for AI Factory microservices architecture. Provides automated performance analysis, regression detection, and continuous integration support for containerized applications.

## System Architecture

### Core Components

1. **docker_benchmark.py** - Primary benchmarking orchestration engine
   - Image build time and size analysis
   - Container startup time measurement
   - Runtime resource utilization monitoring (CPU, memory)
   - Health check validation
   - Functional endpoint testing
   - Baseline comparison and regression detection

2. **run_benchmark.sh** - Shell wrapper with advanced options
   - Service selection and filtering
   - Parallel execution support
   - Baseline management
   - Output format configuration

3. **functional_tests.py** - Comprehensive test suite
   - API endpoint validation
   - Service health checks
   - Integration testing capabilities

4. **quick_benchmark.sh** - Convenience shortcuts for common workflows
5. **docker-compose-benchmark.sh** - Multi-service integration testing

### Directory Structure

```
scripts/benchmark/
├── README.md                    # This documentation
├── docker_benchmark.py          # Primary benchmark engine
├── run_benchmark.sh             # CLI wrapper
├── quick_benchmark.sh           # Workflow shortcuts
├── docker-compose-benchmark.sh  # Integration test runner
├── functional_tests.py          # Test suite implementation
└── requirements.txt             # Python dependencies

benchmark-results/
├── baseline.json                # Performance baseline (version controlled)
├── benchmark-*.json             # Execution results (gitignored)
├── report-*.html                # HTML reports (gitignored)
└── resources-*.csv              # Resource metrics (gitignored)
```

## Getting Started

### Prerequisites

```bash
# Python 3.11+ with pip
python3 --version

# Docker with BuildKit support
docker --version
export DOCKER_BUILDKIT=1

# Install Python dependencies
pip install -r scripts/benchmark/requirements.txt
```

### Quick Start Guide

#### 1. Establish Performance Baseline

Before making any Dockerfile modifications, capture current performance metrics:

```bash
./scripts/benchmark/quick_benchmark.sh baseline
```

This creates `benchmark-results/baseline.json` containing all service metrics.

#### 2. Make Your Changes

Modify Dockerfiles, dependencies, or build configurations as needed.

#### 3. Compare Against Baseline

Execute comparative analysis to detect regressions:

```bash
./scripts/benchmark/quick_benchmark.sh compare
```

#### 4. Review Results

Open generated HTML report for detailed analysis:

```bash
xdg-open benchmark-results/report-*.html
```

## Command Reference

### Quick Benchmark Shortcuts

```bash
# Establish new performance baseline
./scripts/benchmark/quick_benchmark.sh baseline

# Compare current state with baseline
./scripts/benchmark/quick_benchmark.sh compare

# Benchmark specific service types
./scripts/benchmark/quick_benchmark.sh frontend  # Frontend only
./scripts/benchmark/quick_benchmark.sh backend   # All backend services
./scripts/benchmark/quick_benchmark.sh llm       # LLM services only
./scripts/benchmark/quick_benchmark.sh data      # Data services only

# Execute comprehensive benchmark with reports
./scripts/benchmark/quick_benchmark.sh full

# Quick health check (no resource monitoring)
./scripts/benchmark/quick_benchmark.sh quick

# CI/CD optimized execution
./scripts/benchmark/quick_benchmark.sh ci
```

### Advanced Benchmark Commands

#### Single Service Benchmark

```bash
./scripts/benchmark/run_benchmark.sh frontend
```

#### Multiple Service Benchmark with Baseline Comparison

```bash
./scripts/benchmark/run_benchmark.sh \
  --baseline benchmark-results/baseline.json \
  --html \
  frontend rest-api llm-gateway
```

#### Parallel Execution

```bash
./scripts/benchmark/run_benchmark.sh \
  --parallel \
  --html \
  frontend rest-api llm-gateway orchestrator
```

#### Quick Mode (Skip Resource Monitoring)

```bash
./scripts/benchmark/run_benchmark.sh --quick frontend
```

#### Create New Baseline

```bash
./scripts/benchmark/run_benchmark.sh --create-baseline --all
```

### Docker Compose Integration Testing

```bash
# Interactive menu
./scripts/benchmark/docker-compose-benchmark.sh

# Direct commands
./scripts/benchmark/docker-compose-benchmark.sh check    # Health validation
./scripts/benchmark/docker-compose-benchmark.sh stats    # Resource statistics
./scripts/benchmark/docker-compose-benchmark.sh test     # Functional tests
./scripts/benchmark/docker-compose-benchmark.sh full     # Complete benchmark
```

## CI/CD Integration

### Bitbucket Pipelines

The system integrates seamlessly with Bitbucket Pipelines through `bitbucket-pipelines.yml`:

#### Pull Request Workflow

1. **Dockerfile Syntax Validation**
   - Validates all Dockerfiles using `docker build --dry-run`
   - Excludes `node_modules` and `workspace` directories
   - Fails pipeline on syntax errors

2. **Parallel Service Benchmarking**
   - Executes benchmarks concurrently for critical services
   - Independent failure handling per service
   - Generates HTML reports for each service

3. **Regression Analysis**
   - Compares metrics against baseline
   - Applies configurable thresholds
   - Generates detailed regression report

#### Main/Master Branch Workflow

On commits to main/master branches:

1. Execute comprehensive benchmark across all services
2. Consolidate results into new baseline
3. Commit and push updated baseline automatically

#### Custom Pipelines

Manual execution available via Bitbucket UI:

- `benchmark-all` - Complete benchmark suite
- `benchmark-frontend` - Frontend service only
- `create-baseline` - Establish new baseline

### Pipeline Configuration

```yaml
# Example: Pull request validation
pull-requests:
  '**':
    - step: Validate Dockerfile Syntax
    - parallel:
        - step: Benchmark Frontend
        - step: Benchmark REST API
        - step: Benchmark LLM Gateway
        - step: Benchmark Orchestrator
    - step: Regression Analysis
```

## Configuration

### Service Configuration

Services are defined in `docker_benchmark.py` using `ServiceConfig` dataclass:

```python
ServiceConfig(
    name="frontend",
    dockerfile_path="services/frontend/Dockerfile",
    context_path=".",
    healthcheck_url="http://localhost:3000/",
    healthcheck_timeout=60,
    functional_tests=[
        {"endpoint": "/", "method": "GET", "expected_status": 200},
    ],
    dependencies=[],  # e.g., ["redis", "postgres"]
    env={},           # Environment variables for testing
    build_target="runner",  # Multi-stage build target
)
```

### Adding New Service

1. Edit `docker_benchmark.py`
2. Add configuration in `_load_service_configs()` method
3. Optionally update `bitbucket-pipelines.yml` for CI/CD
4. Update baseline with new service metrics

### Regression Thresholds

Configurable in regression analysis script:

| Metric | Default Threshold | Description |
|--------|------------------|-------------|
| `build_time_seconds` | +30% | Acceptable build time increase |
| `image_size_mb` | +15% | Acceptable image size increase |
| `startup_time_seconds` | +40% | Acceptable startup time increase |
| `memory_usage_mb` | +25% | Acceptable memory usage increase |

Thresholds can be adjusted in `bitbucket-pipelines.yml` or local analysis scripts.

## Metrics Collection

### Build Metrics

- **Build Time**: Total time to execute `docker build`
- **Image Size**: Final compressed image size in MB
- **Layer Count**: Number of Docker layers (planned)
- **Cache Hit Rate**: BuildKit cache effectiveness (planned)

### Runtime Metrics

- **Startup Time**: Duration from container start to successful health check
- **Memory Usage**: Average and peak memory consumption
- **CPU Usage**: Average and peak CPU utilization
- **Network I/O**: Data transfer rates (planned)

### Quality Metrics

- **Health Check Status**: Service availability validation
- **Functional Test Results**: Endpoint and integration test outcomes
- **Error Rate**: Percentage of failed operations
- **Response Time**: API endpoint latency

## Output Formats

### JSON Results

```json
{
  "frontend": {
    "service_name": "frontend",
    "timestamp": "2024-01-08T10:00:00Z",
    "build_time_seconds": 65.5,
    "image_size_mb": 285.3,
    "startup_time_seconds": 15.2,
    "memory_usage_mb": 342.5,
    "cpu_percent": 4.2,
    "healthcheck_passed": true,
    "functional_tests_passed": 1,
    "functional_tests_failed": 0,
    "functional_test_details": [
      {
        "test": "GET /",
        "passed": true,
        "expected_status": 200,
        "actual_status": 200,
        "response_time_ms": 234.5
      }
    ],
    "errors": []
  }
}
```

### Baseline Format

Includes metadata for tracking:

```json
{
  "metadata": {
    "created_at": "2024-01-08T10:00:00Z",
    "git_ref": "refs/heads/main",
    "git_sha": "abc123def456",
    "updated_by": "Bitbucket Pipelines",
    "machine": "Intel Core Ultra 7 155U - 14 CPUs - 30GB RAM",
    "docker_version": "29.1.3"
  },
  "frontend": { /* service metrics */ },
  "rest-api": { /* service metrics */ }
}
```

### HTML Reports

Interactive reports include:

- Summary dashboard with key metrics
- Service-by-service detailed analysis
- Functional test results breakdown
- Performance graphs (planned)
- Historical trend analysis (planned)

## Troubleshooting

### Common Issues

#### Missing Dependencies

```bash
# Error: ModuleNotFoundError: No module named 'docker'
pip install docker requests

# Or install all dependencies
pip install -r scripts/benchmark/requirements.txt
```

#### Docker Daemon Connection

```bash
# Error: Cannot connect to Docker daemon
# Verify Docker is running
docker ps

# Check Docker socket permissions
ls -la /var/run/docker.sock
sudo usermod -aG docker $USER
```

#### Healthcheck Timeout

Increase timeout in service configuration:

```python
ServiceConfig(
    name="slow-service",
    healthcheck_timeout=120,  # Increase to 2 minutes
    ...
)
```

#### Port Already in Use

Clean up existing benchmark containers:

```bash
docker ps -a | grep benchmark | awk '{print $1}' | xargs docker rm -f
```

#### Dependency Container Issues

Clean up dependency containers:

```bash
docker ps -a | grep benchmark-dep | awk '{print $1}' | xargs docker rm -f
```

### Debug Mode

Enable verbose output:

```bash
# Set environment variable for detailed logging
export BENCHMARK_DEBUG=1
./scripts/benchmark/run_benchmark.sh frontend
```

## Environment Variables

| Variable | Default | Description |
|----------|---------|-------------|
| `DOCKER_BUILDKIT` | `1` | Enable BuildKit for faster builds |
| `QUICK_MODE` | `false` | Skip resource monitoring for speed |
| `OUTPUT_DIR` | `./benchmark-results` | Output directory path |
| `BASELINE_FILE` | - | Path to baseline comparison file |
| `BENCHMARK_DEBUG` | `false` | Enable verbose logging |

## Performance Best Practices

### Dockerfile Optimization

1. **Use Multi-Stage Builds**: Reduce final image size
2. **Optimize Layer Caching**: Order instructions by change frequency
3. **Minimize Layer Count**: Combine RUN commands where appropriate
4. **Use .dockerignore**: Exclude unnecessary files from context
5. **Pin Base Image Versions**: Ensure reproducible builds

### Benchmark Optimization

1. **Use Quick Mode for Development**: Skip resource monitoring when iterating
2. **Run Parallel Benchmarks**: Utilize `--parallel` flag for multiple services
3. **Cache Docker Layers**: Enable BuildKit caching in CI/CD
4. **Limit Baseline Comparisons**: Only compare when needed

## Development Workflow

### Typical Development Cycle

```bash
# 1. Establish baseline before changes
./scripts/benchmark/quick_benchmark.sh baseline

# 2. Make Dockerfile modifications
vim services/frontend/Dockerfile

# 3. Quick validation
./scripts/benchmark/run_benchmark.sh --quick frontend

# 4. Full benchmark with comparison
./scripts/benchmark/quick_benchmark.sh compare

# 5. Review detailed HTML report
xdg-open benchmark-results/report-*.html

# 6. If acceptable, commit changes
git add services/frontend/Dockerfile
git commit -m "feat: optimize frontend Docker build"
```

### Multi-Service Development

```bash
# Benchmark all backend services in parallel
./scripts/benchmark/run_benchmark.sh \
  --parallel \
  --baseline benchmark-results/baseline.json \
  --html \
  rest-api orchestrator vector-service storage-service
```

### CI/CD Mode

```bash
# Fast execution for CI pipelines
QUICK_MODE=true ./scripts/benchmark/run_benchmark.sh --all
```

## Contributing

### Adding Features

1. **New Metrics**: Extend `BenchmarkResult` dataclass in `docker_benchmark.py`
2. **New Services**: Add configuration in `_load_service_configs()`
3. **New Tests**: Extend `functional_tests.py` with new test methods
4. **Pipeline Changes**: Update `bitbucket-pipelines.yml` as needed

### Code Standards

- Follow PEP 8 for Python code
- Use type hints for function signatures
- Add comprehensive docstrings
- Include inline comments for complex logic
- Test changes locally before committing

## References

### Technical Documentation

- [Docker BuildKit](https://docs.docker.com/build/buildkit/) - Advanced build engine
- [Docker Python SDK](https://docker-py.readthedocs.io/) - Python Docker interface
- [Bitbucket Pipelines](https://support.atlassian.com/bitbucket-cloud/docs/get-started-with-bitbucket-pipelines/) - CI/CD platform

### Performance Resources

- [Docker Build Optimization](https://docs.docker.com/build/building/best-practices/)
- [Multi-Stage Build Patterns](https://docs.docker.com/build/building/multi-stage/)
- [Container Resource Management](https://docs.docker.com/config/containers/resource_constraints/)

## License

Copyright (c) 2024 AI Factory Team. All rights reserved.

## Support

For issues, feature requests, or questions:

1. Check this documentation
2. Review troubleshooting section
3. Consult technical references
4. Contact DevOps team
