#  Migration Guide: Legacy to Unified Provider

**Version**: 1.0.0
**Date**: 2026-01-06
**Target**: AI Factory LLM Services Migration

---

##  Table of Contents

1. [Overview](#overview)
2. [Architecture Comparison](#architecture-comparison)
3. [Migration Benefits](#migration-benefits)
4. [Pre-Migration Checklist](#pre-migration-checklist)
5. [Migration Phases](#migration-phases)
6. [Rollback Plan](#rollback-plan)
7. [Validation & Testing](#validation--testing)
8. [Troubleshooting](#troubleshooting)

---

##  Overview

This guide documents the migration from the **legacy multi-container LLM architecture** to the **unified plugin-based architecture**.

### Current State (Legacy)

```
llm-gateway (routing)
├── groq-service (port 8081)
├── deepseek-service (port 8084)
├── gemini-service (port 8003)
└── anthropic-service (port 8005)

Total: 5 containers, ~1.5GB memory
```

### Target State (Unified)

```
llm-gateway (routing) → llm-unified-provider
                        ├── groq plugin
                        ├── deepseek plugin
                        ├── gemini plugin
                        └── anthropic plugin

Total: 2 containers, ~1.0GB memory
```

---

##  Architecture Comparison

| Aspect | Legacy | Unified | Impact |
|--------|--------|---------|--------|
| **Containers** | 5 (gateway + 4 services) | 2 (gateway optional + unified) | -60% containers |
| **Memory** | ~1.5GB | ~1.0GB | -33% memory |
| **Ports** | 5 ports (8082, 8081, 8084, 8003, 8005) | 2 ports (8086, 9095) | Simplified |
| **Redis DBs** | 3 DBs (0, 2, 3) | 1 DB (0) | Unified cache |
| **API Calls** | Gateway → Service → Provider | Direct → Provider | -1 hop |
| **Health Checks** | 5 independent | 1 unified | Centralized |
| **Code Maintenance** | 5 codebases | 1 codebase + 4 plugins | Easier |
| **Deployment** | 5 builds, 5 deploys | 1 build, 1 deploy | Faster |

---

##  Migration Benefits

### Resource Optimization
- **-60% containers**: From 5 to 2
- **-33% memory**: From 1.5GB to 1.0GB
- **-40% disk**: Single image vs 4 service images
- **-50% CPU**: No inter-service communication overhead

### Operational Benefits
- **Unified cache**: No duplication across Redis DBs
- **Single deployment**: One service to manage vs 4
- **Faster requests**: Eliminates gateway → service hop
- **Better observability**: Centralized metrics and logs
- **Easier debugging**: Single codebase to trace

### Development Benefits
- **Plugin architecture**: Easy to add new providers
- **Shared code**: Common patterns (cache, retry, error handling)
- **Better testing**: 187 tests vs fragmented test suites
- **Type safety**: Full Pydantic v2 validation
- **Modern stack**: FastAPI, async/await, latest SDKs

---

##  Pre-Migration Checklist

### Infrastructure

- [ ] **Docker Compose** updated with `llm-unified-provider` service
- [ ] **Prometheus** configured to scrape unified provider (port 9095)
- [ ] **Redis** is healthy and accessible (redis://redis:6379/0)
- [ ] **API Keys** are set in environment (.env file):
  - `GROQ_API_KEY`
  - `DEEPSEEK_API_KEY`
  - `GEMINI_API_KEY`
  - `ANTHROPIC_API_KEY`

### Testing

- [ ] **Unit tests** pass: `make llm-tests LLM_TEST=unit`
- [ ] **E2E tests** pass: `make llm-tests LLM_TEST=e2e`
- [ ] **Smoke tests** ready: `pytest tests/smoke/ -v`
- [ ] **Benchmarks** baseline recorded: `make llm-tests LLM_TEST=benchmark`

### Backup

- [ ] **Current metrics** exported from Prometheus
- [ ] **Redis data** backed up (if needed)
- [ ] **Service logs** archived for comparison
- [ ] **Current performance** baseline documented

### Communication

- [ ] **Team notified** of migration schedule
- [ ] **Rollback plan** documented and understood
- [ ] **Monitoring** dashboards ready (Grafana)
- [ ] **On-call engineer** assigned

---

##  Migration Phases

### Phase 1: Parallel Deployment (10% Traffic)

**Goal**: Deploy unified provider alongside legacy, route 10% traffic for validation.

#### Steps:

1. **Start unified provider** (already in docker-compose.yml):
   ```bash
   cd /path/to/ai-factory
   docker-compose up -d llm-unified-provider
   ```

2. **Verify health**:
   ```bash
   curl http://localhost:8086/health | jq
   ```

   Expected output:
   ```json
   {
     "status": "healthy",
     "providers": {
       "groq": {"status": "healthy"},
       "deepseek": {"status": "healthy"},
       "gemini": {"status": "healthy"},
       "anthropic": {"status": "healthy"}
     },
     "total_providers": 4,
     "healthy_providers": 4
   }
   ```

3. **Run smoke tests**:
   ```bash
   TARGET_URL=http://localhost:8086 pytest tests/smoke/ -v
   ```

4. **Check Prometheus metrics**:
   - Navigate to http://localhost:9090
   - Search for: `llm_requests_total`
   - Verify job `llm-unified-provider` is UP

5. **Configure 10% traffic split** (optional - if using load balancer):
   - Update load balancer / API gateway to route 10% to port 8086
   - Keep 90% on legacy (port 8082)

#### Success Criteria:
-  All health checks green
-  Smoke tests pass
-  Prometheus scraping metrics
-  No errors in logs
-  Latency comparable to legacy

#### Duration: 2-4 hours

---

### Phase 2: Incremental Rollout (25% → 50% → 75%)

**Goal**: Gradually increase traffic while monitoring performance.

#### 25% Traffic (Day 1-2)

1. **Update traffic split** to 25%
2. **Monitor for 24-48 hours**:
   - Error rate < 0.1%
   - P95 latency < 3s
   - No memory leaks
   - Cache hit rate > 50%

3. **Compare metrics** (legacy vs unified):
   ```promql
   # Request rate
   rate(llm_requests_total[5m])

   # Latency P95
   histogram_quantile(0.95, rate(llm_request_duration_seconds_bucket[5m]))

   # Error rate
   rate(llm_errors_total[5m])
   ```

#### 50% Traffic (Day 3-4)

1. **Update traffic split** to 50%
2. **Monitor for 24-48 hours**
3. **Stress test** under load:
   ```bash
   # Run benchmarks against unified provider
   pytest tests/benchmarks/ -v --benchmark-only
   ```

#### 75% Traffic (Day 5-6)

1. **Update traffic split** to 75%
2. **Monitor for 24-48 hours**
3. **Validate all providers** under production load

#### Success Criteria (Each Phase):
-  Error rate < 0.1%
-  Latency within 10% of legacy
-  No memory/CPU spikes
-  Cache functioning correctly
-  All 4 providers responding

---

### Phase 3: Full Cutover (100%)

**Goal**: Route all traffic to unified provider, deprecate legacy services.

#### Steps:

1. **Final validation**:
   - Run full test suite: `make llm-tests LLM_TEST=all`
   - Verify all metrics stable at 75% for 48+ hours

2. **Route 100% traffic**:
   - Update load balancer / API gateway
   - OR update services to use new endpoint:
     ```yaml
     # For services consuming LLM gateway
     LLM_GATEWAY_URL: "http://llm-unified-provider:8000"
     ```

3. **Monitor closely for 4-8 hours**:
   - Watch Grafana dashboards
   - Monitor error logs
   - Check Prometheus alerts

4. **Stop legacy services** (after 24 hours stable):
   ```bash
   docker-compose stop groq-service deepseek-service gemini-service anthropic-service
   ```

5. **Keep legacy stopped** (not removed) for 7 days as rollback option

#### Success Criteria:
-  100% traffic on unified provider
-  Legacy services stopped
-  No degradation in performance
-  Team confident in new system

#### Duration: 1-2 days

---

### Phase 4: Cleanup (After 7 Days)

**Goal**: Remove legacy services permanently.

#### Steps:

1. **Verify stability** (7+ days at 100% with no issues)

2. **Remove legacy services** from docker-compose.yml:
   ```yaml
   # Comment out or remove:
   # - groq-service
   # - deepseek-service
   # - gemini-service
   # - anthropic-service
   ```

3. **Clean up Docker**:
   ```bash
   # Remove stopped containers
   docker-compose rm groq-service deepseek-service gemini-service anthropic-service

   # Remove old images
   docker rmi ia-factory-groq-service
   docker rmi ia-factory-deepseek-service
   docker rmi ia-factory-gemini-service
   docker rmi ia-factory-anthropic-service
   ```

4. **Update documentation**:
   - Mark legacy services as deprecated
   - Update architecture diagrams
   - Document new endpoints

5. **Archive metrics and logs** from legacy period

---

##  Rollback Plan

### When to Rollback

Rollback if ANY of these occur:
- Error rate > 1% sustained for 30+ minutes
- P95 latency > 2x legacy for 30+ minutes
- Memory leak detected (continuous growth)
- Critical bug affecting production
- Team consensus to rollback

### Immediate Rollback (< 1 hour)

If unified provider fails completely:

1. **Restart legacy services**:
   ```bash
   docker-compose up -d groq-service deepseek-service gemini-service anthropic-service
   ```

2. **Route 100% to legacy**:
   - Revert load balancer config
   - OR revert services to old URL:
     ```yaml
     LLM_GATEWAY_URL: "http://llm-gateway:8000"
     ```

3. **Stop unified provider**:
   ```bash
   docker-compose stop llm-unified-provider
   ```

4. **Verify legacy working**:
   ```bash
   curl http://localhost:8082/health | jq
   ```

### Gradual Rollback

If unified provider is degraded but functional:

1. **Reduce traffic** progressively: 75% → 50% → 25% → 0%
2. **Diagnose issue** in parallel
3. **Fix and redeploy** OR complete rollback

### Post-Rollback

1. **Root cause analysis**:
   - Review logs
   - Analyze metrics
   - Identify failure point

2. **Document issue** and resolution

3. **Re-plan migration** with fixes

---

##  Validation & Testing

### Pre-Migration Tests

```bash
# 1. Unit tests
make llm-tests LLM_TEST=unit

# 2. Integration tests
make llm-tests LLM_TEST=integration

# 3. E2E tests
make llm-tests LLM_TEST=e2e

# 4. Benchmarks (baseline)
make llm-tests LLM_TEST=benchmark
```

### Post-Migration Tests

```bash
# 1. Smoke tests against unified provider
TARGET_URL=http://localhost:8086 pytest tests/smoke/ -v

# 2. Load test
# (Use your load testing tool to simulate production traffic)

# 3. Compare benchmarks
pytest tests/benchmarks/ -v --benchmark-compare
```

### Continuous Monitoring

**Grafana Dashboard Metrics**:
- Request rate: `rate(llm_requests_total[5m])`
- Latency P50/P95/P99: `histogram_quantile(0.95, rate(llm_request_duration_seconds_bucket[5m]))`
- Error rate: `rate(llm_errors_total[5m])`
- Cache hit ratio: `llm_cache_hits_total / (llm_cache_hits_total + llm_cache_misses_total)`
- Active requests: `llm_active_requests`
- Provider health: `llm_provider_health`

---

##  Troubleshooting

### Issue: Unified provider not starting

**Symptoms**: Container exits immediately

**Diagnosis**:
```bash
docker logs ia-factory-llm-unified-provider
```

**Common Causes**:
1. Missing API keys → Check .env file
2. Redis unreachable → Check `docker-compose logs redis`
3. Port conflict → Check if port 8086 is free

**Solution**:
```bash
# Fix .env and restart
docker-compose up -d llm-unified-provider
```

---

### Issue: High latency

**Symptoms**: Requests taking > 5s

**Diagnosis**:
```bash
# Check metrics
curl http://localhost:9095/metrics | grep duration
```

**Common Causes**:
1. Cold start (first requests) → Wait 30s for warmup
2. Provider API slow → Check provider status
3. Cache miss → Monitor cache hit rate

**Solution**:
- Increase timeout if needed
- Check provider health: `curl http://localhost:8086/health`

---

### Issue: Cache not working

**Symptoms**: Cache hit rate = 0%

**Diagnosis**:
```bash
curl http://localhost:8086/cache/stats | jq
```

**Common Causes**:
1. Redis connection failed → Check Redis health
2. ENABLE_CACHE=false → Check environment variable
3. Cache key generation issue → Check logs

**Solution**:
```bash
# Verify Redis
docker exec ia-factory-redis redis-cli PING

# Check cache config
docker exec ia-factory-llm-unified-provider env | grep CACHE
```

---

### Issue: Prometheus not scraping

**Symptoms**: No metrics in Prometheus

**Diagnosis**:
- Navigate to http://localhost:9090/targets
- Find `llm-unified-provider` job

**Common Causes**:
1. Wrong metrics port → Should be 9095 (not 9090)
2. Prometheus config not reloaded → Restart Prometheus
3. Network issue → Check `ia-factory-network`

**Solution**:
```bash
# Reload Prometheus config
docker exec ia-factory-prometheus kill -HUP 1

# Or restart
docker-compose restart prometheus
```

---

##  Success Metrics

Track these KPIs during and after migration:

| Metric | Target | Measurement |
|--------|--------|-------------|
| Uptime | > 99.9% | Grafana dashboard |
| Error Rate | < 0.1% | `llm_errors_total` |
| P95 Latency | < 3s | `llm_request_duration_seconds` |
| Cache Hit Rate | > 50% | `llm_cache_hits_total / total` |
| Memory Usage | < 1GB | Docker stats |
| CPU Usage | < 2 cores | Docker stats |
| Deployment Time | < 5 min | CI/CD pipeline |

---

##  Support

**Issues**: File at https://github.com/your-org/ai-factory/issues
**Oncall**: [Your oncall rotation]
**Slack**: #ai-factory-ops

---

**Last Updated**: 2026-01-06
**Version**: 1.0.0
