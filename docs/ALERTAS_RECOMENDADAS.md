# 📊 ANÁLISIS DE DASHBOARDS Y ALERTAS RECOMENDADAS

## 📈 DASHBOARDS ENCONTRADOS (8 Total)

### 1. **api-performance.json** 🚀
**Métricas clave:**
- API Throughput (req/s)
- Avg Response Time (ms) → Threshold: 100ms (yellow), 500ms (red)
- Total Requests (all-time)
- Endpoints count

**Umbrales recomendados:**
```
✅ Average Response Time > 200ms → WARNING
✅ Average Response Time > 500ms → CRITICAL
✅ Error Rate > 5% → WARNING
✅ Error Rate > 10% → CRITICAL
✅ API Throughput < 1 req/s → WARNING (posible problema)
```

---

### 2. **agent-workload.json** 🤖
**Métricas clave:**
- CPU Usage by Agent → Threshold: 50% (yellow), 80% (red)
- Memory Usage by Agent → Threshold: 400MB (yellow), 600MB (red)
- Network RX/TX
- Task execution time

**Umbrales recomendados:**
```
✅ Agent CPU > 75% for 5m → WARNING
✅ Agent CPU > 90% for 10m → CRITICAL
✅ Agent Memory > 500MB for 5m → WARNING
✅ Agent Memory > 700MB for 5m → CRITICAL
✅ Agent Task Latency > 30s → WARNING
```

---

### 3. **token-metrics.json** 💰
**Métricas clave:**
- Total Prompt Tokens
- Total Completion Tokens
- Daily token spend rate
- Cost per model

**Umbrales recomendados:**
```
✅ Token Burn Rate > 100k tokens/min → WARNING
✅ Token Burn Rate > 200k tokens/min → CRITICAL
✅ Daily Cost > 500$ → WARNING
✅ Daily Cost > 1000$ → CRITICAL
✅ Cost Anomaly (2x above average) → WARNING
```

---

### 4. **container-metrics.json** 📦
**Métricas clave:**
- Healthy/Unhealthy containers
- Container CPU usage
- Container Memory usage
- Container Network I/O
- Container Disk I/O

**Umbrales recomendados:**
```
✅ Unhealthy Containers > 0 → CRITICAL (immediate)
✅ Container CPU > 85% for 10m → WARNING
✅ Container Memory > 90% for 5m → WARNING (ya está configurado)
✅ Container Restart Rate > 3 in 1h → WARNING
```

---

### 5. **mcp-services.json** 🔌
**Métricas clave:**
- Concurrent Requests
- Active Plugins
- Plugin Availability
- Request Rate by Plugin

**Umbrales recomendados:**
```
✅ Concurrent Requests > 50 → WARNING
✅ Concurrent Requests > 100 → CRITICAL
✅ Plugin Availability < 100% → WARNING
✅ Plugin Error Rate > 5% → WARNING
```

---

### 6. **system-resources.json** 🖥️
**Métricas clave:**
- Host CPU Usage → Threshold: 60% (yellow), 80% (red)
- Host Memory Usage → Threshold: 70% (yellow), 85% (red)
- Host Disk Usage

**Umbrales recomendados:**
```
✅ Host CPU > 75% for 10m → WARNING
✅ Host CPU > 90% for 5m → CRITICAL
✅ Host Memory > 80% for 5m → WARNING
✅ Host Memory > 95% for 5m → CRITICAL
✅ Host Disk > 80% → WARNING
✅ Host Disk > 90% → CRITICAL
```

---

### 7. **network-analysis.json** 🌐
**Métricas clave:**
- Network RX/TX bytes
- Packet loss rate
- Network errors

**Umbrales recomendados:**
```
✅ Packet Loss > 0.1% → WARNING
✅ Packet Loss > 1% → CRITICAL
✅ Network Errors > 10 in 5m → WARNING
```

---

### 8. **container-metrics.json** (health status) 🏥
**Métricas clave:**
- Service UP/DOWN status
- Health check status

**Umbrales recomendados:**
```
✅ Service Down for 2m → CRITICAL (ya está)
✅ Multiple Services Down → CRITICAL
```

---

## 🎯 ALERTAS A IMPLEMENTAR (15 NUEVAS RECOMENDADAS)

| ID | Alerta | Métrica | Umbral | Severidad | Duración |
|----|----|-----|----|----|----|
| 1 | **HighResponseTime** | API response time | > 200ms | ⚠️ WARNING | 5m |
| 2 | **CriticalResponseTime** | API response time | > 500ms | 🔴 CRITICAL | 2m |
| 3 | **AgentCPUHigh** | Agent CPU | > 75% | ⚠️ WARNING | 5m |
| 4 | **AgentCPUCritical** | Agent CPU | > 90% | 🔴 CRITICAL | 10m |
| 5 | **AgentMemoryHigh** | Agent Memory | > 500MB | ⚠️ WARNING | 5m |
| 6 | **AgentMemoryCritical** | Agent Memory | > 700MB | 🔴 CRITICAL | 5m |
| 7 | **TokenBurnRateHigh** | Token/min | > 100k/min | ⚠️ WARNING | 5m |
| 8 | **TokenBurnRateCritical** | Token/min | > 200k/min | 🔴 CRITICAL | 5m |
| 9 | **DailyCostHigh** | Cost $ | > 500$/day | ⚠️ WARNING | 10m |
| 10 | **UnhealthyContainers** | Container health | > 0 unhealthy | 🔴 CRITICAL | 1m |
| 11 | **MCPConcurrentHigh** | MCP concurrent req | > 50 | ⚠️ WARNING | 5m |
| 12 | **MCPConcurrentCritical** | MCP concurrent req | > 100 | 🔴 CRITICAL | 2m |
| 13 | **HostCPUHigh** | Host CPU | > 75% | ⚠️ WARNING | 10m |
| 14 | **HostMemoryHigh** | Host Memory | > 80% | ⚠️ WARNING | 5m |
| 15 | **PacketLossDetected** | Packet loss | > 0.1% | ⚠️ WARNING | 5m |

---

## 📝 EXPRESIONES PROMETHEUS LISTAS

```yaml
# 1. API Response Time High
histogram_quantile(0.95, rate(http_request_duration_seconds_bucket[5m])) > 0.2

# 2. Agent CPU High
sum by (container_label_com_docker_compose_service) (rate(container_cpu_usage_seconds_total{container_label_com_docker_compose_service=~"architect-agent|developer-agent|owner-agent"}[5m])) > 0.75

# 3. Agent Memory High
sum by (container_label_com_docker_compose_service) (container_memory_usage_bytes{container_label_com_docker_compose_service=~"architect-agent|developer-agent|owner-agent"}) / 1024 / 1024 > 500

# 4. Token Burn Rate High
rate(llm_tokens_total[1m]) > 100000

# 5. Unhealthy Containers
count(container_health_status == 0) > 0

# 6. MCP Concurrent Requests High
sum(mcp_concurrent_requests) > 50

# 7. Host CPU High
100 - (avg(rate(node_cpu_seconds_total{mode="idle"}[5m])) * 100) > 75

# 8. Host Memory High
(1 - (node_memory_MemAvailable_bytes / node_memory_MemTotal_bytes)) * 100 > 80

# 9. Packet Loss Detected
rate(node_network_receive_errs_total[5m]) > 0.1
```

---

## ✅ RECOMENDACIÓN FINAL

**Implementar en orden de criticidad:**

### 🔴 Fase 1 (INMEDIATO - Críticas):
- HighResponseTime (API > 200ms)
- UnhealthyContainers
- AgentMemoryCritical
- MCPConcurrentCritical

### 🟡 Fase 2 (Próxima semana - Warnings):
- AgentCPUHigh
- TokenBurnRateHigh
- HostCPUHigh
- HostMemoryHigh

### 🟢 Fase 3 (Después - Monitoreo):
- PacketLossDetected
- MCPConcurrentHigh
- DailyCostHigh

---

**¿Quieres que implemente todas estas alertas ahora?** 🚀
