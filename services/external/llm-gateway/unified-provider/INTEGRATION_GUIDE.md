#  Integration Guide: Unified Provider with AI Factory Infrastructure

**Version**: 1.0.0
**Date**: 2026-01-06
**Target**: AI Factory Infrastructure Integration

---

##  Table of Contents

1. [Overview](#overview)
2. [Infrastructure Components](#infrastructure-components)
3. [Network Integration](#network-integration)
4. [Redis Integration](#redis-integration)
5. [Prometheus & Monitoring](#prometheus--monitoring)
6. [Service Dependencies](#service-dependencies)
7. [Environment Configuration](#environment-configuration)
8. [Deployment Integration](#deployment-integration)

---

##  Overview

The unified provider integrates seamlessly with AI Factory's existing infrastructure:

```
┌─────────────────────────────────────────────────────────────────┐
│                      AI Factory Infrastructure                   │
├─────────────────────────────────────────────────────────────────┤
│                                                                   │
│  ┌──────────────┐     ┌─────────────────┐    ┌──────────────┐  │
│  │   Services   │────▶│ llm-unified-    │◀───│    Redis     │  │
│  │  (Agents,    │     │   provider      │    │  (Cache DB)  │  │
│  │  Orchestr.)  │     │                 │    └──────────────┘  │
│  └──────────────┘     └─────────────────┘                       │
│         │                       │                                │
│         │                       ▼                                │
│         │              ┌──────────────┐                          │
│         └─────────────▶│  Prometheus  │◀────┐                   │
│                        │  (Metrics)   │     │                   │
│                        └──────────────┘     │                   │
│                                              │                   │
│                        ┌──────────────┐     │                   │
│                        │   Grafana    │─────┘                   │
│                        │ (Dashboards) │                         │
│                        └──────────────┘                         │
│                                                                   │
│  Network: ia-factory-network                                     │
└─────────────────────────────────────────────────────────────────┘
```

---

##  Infrastructure Components

### Shared Infrastructure (Already Exists)

| Component | Container | Port | Purpose |
|-----------|-----------|------|---------|
| **Redis** | `ia-factory-redis` | 6379 | Shared cache layer |
| **Prometheus** | `ia-factory-prometheus` | 9090 | Metrics collection |
| **Grafana** | `ia-factory-grafana` | 3001 | Metrics visualization |
| **AlertManager** | `ia-factory-alertmanager` | 9093 | Alert routing |
| **Kong** | `ia-factory-kong` | 8080, 8090 | API Gateway (optional) |

### New Service

| Component | Container | Ports | Purpose |
|-----------|-----------|-------|---------|
| **Unified Provider** | `ia-factory-llm-unified-provider` | 8086 (API), 9095 (metrics) | Consolidated LLM service |

---

##  Network Integration

### Docker Network: `ia-factory-network`

All services communicate through the shared Docker bridge network.

**Network Configuration**:
```yaml
networks:
  ia-factory-network:
    driver: bridge
    name: ia-factory-network
```

### Service Discovery

Services use Docker's internal DNS resolution:

```
Service Name              → Resolves To
─────────────────────────   ──────────────────────
redis                       ia-factory-redis
llm-unified-provider        ia-factory-llm-unified-provider
prometheus                  ia-factory-prometheus
```

### Port Mapping

**Unified Provider**:
- **8086** (host) → 8000 (container): Main API
- **9095** (host) → 9090 (container): Prometheus metrics

**Rationale**:
- Port 8086 chosen to avoid conflict with legacy services
- Port 9095 for metrics to distinguish from service port

---

##  Redis Integration

### Connection Details

**URL**: `redis://redis:6379/0`

- **Host**: `redis` (Docker service name)
- **Port**: `6379` (default Redis port)
- **Database**: `0` (shared with groq-service)
- **Password**: None (internal network, optional for production)

### Cache Configuration

```yaml
environment:
  REDIS_URL: "redis://redis:6379/0"
  ENABLE_CACHE: "true"
  CACHE_TTL_SECONDS: "300"  # 5 minutes
  CACHE_MAX_SIZE_MB: "512"
```

### Cache Key Format

```
llm:unified:{provider}:{hash}

Examples:
- llm:unified:groq:a1b2c3d4e5f6...
- llm:unified:deepseek:b2c3d4e5f6a7...
```

### Cache Behavior

1. **Cache Key Generation**:
   - Hash of: provider, model, messages, temperature, max_tokens, top_p
   - Consistent across requests with same parameters

2. **TTL Management**:
   - Default: 300 seconds (5 minutes)
   - Configurable via `CACHE_TTL_SECONDS`
   - LRU eviction when max size reached

3. **Cache Invalidation**:
   - Manual: `DELETE /cache/clear?pattern=llm:unified:*`
   - Automatic: TTL expiration or LRU eviction

### Monitoring Cache

**Prometheus Metrics**:
```promql
# Cache hit rate
llm_cache_hits_total / (llm_cache_hits_total + llm_cache_misses_total)

# Cache hits by provider
rate(llm_cache_hits_total[5m])

# Cache misses by provider
rate(llm_cache_misses_total[5m])
```

**API Endpoint**:
```bash
curl http://localhost:8086/cache/stats | jq
```

---

##  Prometheus & Monitoring

### Metrics Endpoint

**URL**: `http://llm-unified-provider:9090/metrics`

**Exposed Metrics**:

#### Application Info
```
llm_unified_provider_info{version="1.0.0", environment="production"}
```

#### Request Metrics
```
# Total requests by provider, model, status
llm_requests_total{provider="groq", model="llama-3.3-70b-versatile", status="success"}

# Request duration histogram
llm_request_duration_seconds{provider="groq", model="llama-3.3-70b-versatile"}
```

#### Cache Metrics
```
# Cache hits/misses
llm_cache_hits_total{provider="groq"}
llm_cache_misses_total{provider="groq"}
```

#### Token Metrics
```
# Tokens consumed by provider, model, type (prompt/completion/total)
llm_tokens_consumed_total{provider="groq", model="llama-3.3-70b-versatile", type="total"}
```

#### Provider Health
```
# Provider health (1=healthy, 0=unhealthy)
llm_provider_health{provider="groq"}
```

#### Active Requests
```
# Currently active requests
llm_active_requests{provider="groq"}
```

#### Error Metrics
```
# Total errors by provider and type
llm_errors_total{provider="groq", error_type="provider_error"}
```

### Prometheus Configuration

**File**: `/ai-factory/config/prometheus/prometheus.yml`

```yaml
scrape_configs:
  - job_name: 'llm-unified-provider'
    metrics_path: '/metrics'
    scrape_interval: 15s
    scrape_timeout: 10s
    static_configs:
      - targets: ['llm-unified-provider:9090']
        labels:
          component: 'llm'
          layer: 'external'
          architecture: 'unified'
```

### Grafana Dashboards

**Recommended Queries**:

1. **Request Rate**:
   ```promql
   rate(llm_requests_total[5m])
   ```

2. **Latency P95**:
   ```promql
   histogram_quantile(0.95, rate(llm_request_duration_seconds_bucket[5m]))
   ```

3. **Error Rate**:
   ```promql
   rate(llm_errors_total[5m]) / rate(llm_requests_total[5m])
   ```

4. **Cache Hit Rate**:
   ```promql
   sum(rate(llm_cache_hits_total[5m])) /
   (sum(rate(llm_cache_hits_total[5m])) + sum(rate(llm_cache_misses_total[5m])))
   ```

5. **Provider Health**:
   ```promql
   llm_provider_health
   ```

6. **Tokens per Minute**:
   ```promql
   rate(llm_tokens_consumed_total{type="total"}[5m]) * 60
   ```

---

##  Service Dependencies

### Services Consuming LLM Gateway

The following services need to be updated to use the unified provider:

#### 1. **Architect Agent**

**File**: `services/core/agent-layer/architect-agent/app/config.py`

**Current**:
```python
LLM_GATEWAY_URL = os.getenv("LLM_GATEWAY_URL", "http://llm-gateway:8000")
```

**Migration Option A** (Use unified provider directly):
```python
LLM_GATEWAY_URL = os.getenv("LLM_GATEWAY_URL", "http://llm-unified-provider:8000")
```

**Migration Option B** (Keep gateway for routing):
```python
# Keep existing - gateway will route to unified provider
LLM_GATEWAY_URL = os.getenv("LLM_GATEWAY_URL", "http://llm-gateway:8000")
```

#### 2. **Owner Agent**

**File**: `services/core/agent-layer/owner-agent/app/services/llm_client.py`

Same options as Architect Agent.

#### 3. **Developer Agent**

**File**: `services/core/agent-layer/developer-agent/app/llm_adapter.py`

Same options as Architect Agent.

#### 4. **Orchestrator**

**File**: `services/core/orchestration/orchestrator/app/config.py`

Same options as Architect Agent.

### Migration Strategy

**Recommended**: Keep using `llm-gateway` as routing layer initially:

```
Services → llm-gateway → llm-unified-provider
```

**Benefits**:
- No service code changes required
- Gateway provides additional routing/fallback logic
- Easier rollback if needed

**Alternative**: Direct integration (after validation):

```
Services → llm-unified-provider
```

**Benefits**:
- Eliminates one hop (lower latency)
- Simpler architecture
- Remove llm-gateway eventually

---

##  Environment Configuration

### Required Environment Variables

**In `.env` file**:
```bash
# API Keys (REQUIRED)
GROQ_API_KEY=gsk_...
DEEPSEEK_API_KEY=sk-...
GEMINI_API_KEY=AI...
ANTHROPIC_API_KEY=sk-ant-...

# Environment (OPTIONAL)
ENVIRONMENT=production  # or development
LOG_LEVEL=INFO

# Providers (OPTIONAL - defaults to all)
ENABLED_PROVIDERS=groq,deepseek,gemini,anthropic
```

### Docker Compose Integration

**Already configured in `/ai-factory/docker-compose.yml`**:

```yaml
llm-unified-provider:
  build:
    context: services/external/llm-gateway/unified-provider
    dockerfile: Dockerfile
    target: production
  container_name: ia-factory-llm-unified-provider
  ports:
    - "8086:8000"
    - "9095:9090"
  environment:
    REDIS_URL: "redis://redis:6379/0"
    ENABLE_CACHE: "true"
    GROQ_API_KEY: ${GROQ_API_KEY}
    DEEPSEEK_API_KEY: ${DEEPSEEK_API_KEY}
    GEMINI_API_KEY: ${GEMINI_API_KEY}
    ANTHROPIC_API_KEY: ${ANTHROPIC_API_KEY}
  depends_on:
    redis:
      condition: service_healthy
  networks:
    - ia-factory-network
  restart: unless-stopped
```

---

##  Deployment Integration

### Starting the Service

**1. Via Docker Compose** (Recommended):
```bash
cd /path/to/ai-factory
docker-compose up -d llm-unified-provider
```

**2. Verify health**:
```bash
curl http://localhost:8086/health | jq
```

**3. Check logs**:
```bash
docker logs -f ia-factory-llm-unified-provider
```

### Health Checks

**Docker Health Check**:
```yaml
healthcheck:
  test: [ "CMD", "python3", "-c", "import http.client; conn = http.client.HTTPConnection('localhost', 8000, timeout=2); conn.request('GET', '/health'); exit(0 if conn.getresponse().status == 200 else 1)" ]
  interval: 15s
  timeout: 10s
  retries: 3
  start_period: 40s
```

**Manual Health Check**:
```bash
# Overall health
curl http://localhost:8086/health

# Provider list
curl http://localhost:8086/providers

# Model list
curl http://localhost:8086/models
```

### Resource Limits

**Configured in docker-compose.yml**:
```yaml
deploy:
  resources:
    limits:
      cpus: '2.0'
      memory: 1G
    reservations:
      cpus: '1.0'
      memory: 512M
```

**Rationale**:
- **2 CPUs**: Handles concurrent requests + async I/O
- **1GB memory**: Consolidates 4 services (4 × 256MB = 1GB)
- Reservations ensure minimum guaranteed resources

---

##  Integration Checklist

### Pre-Integration

- [ ] `.env` file has all 4 API keys
- [ ] Redis is running and healthy
- [ ] Prometheus is running and healthy
- [ ] Docker network `ia-factory-network` exists
- [ ] Ports 8086 and 9095 are available

### Integration Steps

- [ ] Add `llm-unified-provider` to docker-compose.yml ( Already done)
- [ ] Add Prometheus scrape job ( Already done)
- [ ] Start unified provider: `docker-compose up -d llm-unified-provider`
- [ ] Verify health: `curl http://localhost:8086/health`
- [ ] Run smoke tests: `TARGET_URL=http://localhost:8086 pytest tests/smoke/ -v`
- [ ] Check Prometheus: Navigate to http://localhost:9090/targets
- [ ] Check Grafana: Add unified provider dashboard
- [ ] Monitor logs: `docker logs -f ia-factory-llm-unified-provider`

### Post-Integration

- [ ] All 4 providers showing healthy
- [ ] Prometheus scraping metrics successfully
- [ ] Cache working (check `/cache/stats`)
- [ ] No errors in logs
- [ ] Latency acceptable (< 3s P95)
- [ ] Memory usage stable (< 1GB)

---

##  Troubleshooting Integration

### Issue: Cannot connect to Redis

**Symptoms**:
```
ERROR: Cannot connect to Redis at redis://redis:6379/0
```

**Solution**:
```bash
# Check Redis is running
docker ps | grep redis

# Check Redis health
docker exec ia-factory-redis redis-cli PING

# Check network
docker network inspect ia-factory-network | grep llm-unified-provider
```

---

### Issue: Prometheus not scraping

**Symptoms**: No metrics in Prometheus UI

**Solution**:
```bash
# Reload Prometheus config
docker exec ia-factory-prometheus kill -HUP 1

# Check Prometheus logs
docker logs ia-factory-prometheus | grep llm-unified

# Verify metrics endpoint
curl http://localhost:9095/metrics
```

---

### Issue: High memory usage

**Symptoms**: Container using > 1.5GB memory

**Solution**:
```bash
# Check memory stats
docker stats ia-factory-llm-unified-provider

# Check for memory leaks (restart as temporary fix)
docker-compose restart llm-unified-provider

# Review logs for anomalies
docker logs ia-factory-llm-unified-provider | grep -i error
```

---

##  Additional Resources

- **Architecture**: See `ARCHITECTURE.md`
- **Testing**: See `TESTING_GUIDE.md`
- **Migration**: See `MIGRATION_GUIDE.md`
- **API Docs**: http://localhost:8086/docs (development only)
- **Prometheus**: http://localhost:9090
- **Grafana**: http://localhost:3001

---

**Last Updated**: 2026-01-06
**Version**: 1.0.0
