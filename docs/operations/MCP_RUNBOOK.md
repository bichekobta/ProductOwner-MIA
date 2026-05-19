# MCP Runbook - Guía Operacional

**Versión:** 2.1.0  
**Última actualización:** 2025-10-29  
**Servicios:** MCP-Hub, MCP-Proxy, Kong Gateway

---

## 📋 Tabla de Contenidos

1. [Arquitectura Overview](#arquitectura-overview)
2. [Health Checks](#health-checks)
3. [Operaciones Comunes](#operaciones-comunes)
4. [Troubleshooting](#troubleshooting)
5. [Alertas y Respuestas](#alertas-y-respuestas)
6. [Rollback Plan](#rollback-plan)
7. [Métricas Clave](#métricas-clave)

---

## 🏗️ Arquitectura Overview

### Componentes MCP

```
Cliente
   ↓
Kong Gateway (puerto 8080)
   ├→ /mcp-hub → MCP-Hub (puerto 8001)
   │    ├→ Atlassian Plugin (Jira, Confluence)
   │    └→ GitHub Plugin (vía MCP-Proxy)
   │
   └→ /mcp-proxy → MCP-Proxy (puerto 8002)
        └→ GitHub MCP Server (Go, stdio)
```

### Flujos de Datos

1. **Cliente → MCP-Hub → Atlassian**
   ```
   Cliente → Kong → MCP-Hub → Jira/Confluence API
   ```

2. **Cliente → MCP-Hub → GitHub (vía Proxy)**
   ```
   Cliente → Kong → MCP-Hub → Kong → MCP-Proxy → GitHub MCP Server → GitHub API
   ```

### Protecciones Globales

- ✅ **Rate Limiting:** 100-500 req/min (Kong)
- ✅ **Retry:** 2-3 attempts automáticos
- ✅ **Circuit Breaker:** 5 failures → OPEN
- ✅ **Correlation ID:** Tracing E2E
- ✅ **Security Headers:** 5 headers
- ✅ **Input Validation:** Pydantic v2

---

## 🏥 Health Checks

### Verificar Estado de Servicios

```bash
# 1. Kong Gateway
curl -s http://localhost:8000/status | jq '.server.connections_accepted'
# Esperado: Número > 0

# 2. MCP-Hub
curl -s http://localhost:8001/health | jq '.status'
# Esperado: "healthy"

# 3. MCP-Proxy
curl -s http://localhost:8002/health | jq '.status'
# Esperado: "healthy"

# 4. MCP-Proxy vía Kong
curl -s http://localhost:8080/mcp-proxy/health | jq '.status'
# Esperado: "healthy"

# 5. Prometheus
curl -s http://localhost:9090/-/healthy
# Esperado: HTTP 200

# 6. Grafana
curl -s http://localhost:3000/api/health | jq '.database'
# Esperado: "ok"
```

### Health Check Script Completo

```bash
#!/bin/bash
# health_check_all.sh

echo "🔍 Verificando servicios MCP..."

services=(
  "Kong:http://localhost:8000/status"
  "MCP-Hub:http://localhost:8001/health"
  "MCP-Proxy:http://localhost:8002/health"
  "MCP-Proxy-via-Kong:http://localhost:8080/mcp-proxy/health"
  "Prometheus:http://localhost:9090/-/healthy"
  "Grafana:http://localhost:3000/api/health"
)

for service in "${services[@]}"; do
  name="${service%%:*}"
  url="${service#*:}"
  
  if curl -sf "$url" > /dev/null 2>&1; then
    echo "✅ $name: OK"
  else
    echo "❌ $name: DOWN"
  fi
done
```

---

## 🛠️ Operaciones Comunes

### 1. Restart de Servicios

#### Restart MCP-Hub

```bash
docker compose restart mcp-hub

# Verificar logs
docker compose logs --tail=50 -f mcp-hub

# Verificar health
sleep 5
curl http://localhost:8001/health
```

#### Restart MCP-Proxy

```bash
docker compose restart mcp-proxy

# Verificar logs
docker compose logs --tail=50 -f mcp-proxy

# Verificar health
sleep 5
curl http://localhost:8002/health
```

#### Restart Kong

```bash
docker compose restart kong

# Verificar configuración
curl http://localhost:8001/services | jq '.data[] | {name, url}'

# Reload sin downtime (si solo cambió config)
docker compose exec kong kong reload
```

### 2. Reload de Configuración Kong

**Sin downtime:**

```bash
# 1. Validar nueva configuración
docker compose exec kong kong check /etc/kong/kong.yml

# 2. Reload gracefully
docker compose exec kong kong reload

# 3. Verificar que cargó correctamente
curl http://localhost:8001/services | jq '.data[].name'
```

### 3. Ver Logs en Tiempo Real

```bash
# MCP-Hub
docker compose logs -f mcp-hub

# MCP-Proxy
docker compose logs -f mcp-proxy

# Kong
docker compose logs -f kong

# Todos los servicios MCP
docker compose logs -f mcp-hub mcp-proxy kong
```

### 4. Ver Métricas

```bash
# MCP-Hub metrics
curl -s http://localhost:8001/metrics | grep mcp_

# MCP-Proxy metrics
curl -s http://localhost:8002/metrics | grep proxy_

# Kong metrics (vía Prometheus)
curl -s http://localhost:8080/metrics | grep kong_

# Circuit breaker state
curl -s http://localhost:8001/metrics | grep mcp_circuit_breaker_state
```

### 5. Test de Tool Call

```bash
# Via Kong (recomendado)
curl -X POST http://localhost:8080/mcp-hub/mcp/tools/call \
  -H "Content-Type: application/json" \
  -d '{
    "name": "jira_search_issues",
    "arguments": {
      "jql": "project=TEST",
      "max_results": 5
    }
  }'

# Direct (solo para debugging)
curl -X POST http://localhost:8001/mcp/tools/call \
  -H "Content-Type: application/json" \
  -d '{
    "name": "jira_search_issues",
    "arguments": {
      "jql": "project=TEST",
      "max_results": 5
    }
  }'
```

---

## 🔧 Troubleshooting

### Problema 1: MCP-Hub no puede conectarse a MCP-Proxy

**Síntomas:**
- Logs MCP-Hub: `❌ Failed to connect to http://kong:8080/mcp-proxy`
- GitHub tools no disponibles (0 tools)

**Diagnóstico:**
```bash
# 1. Verificar que MCP-Proxy esté running
docker compose ps mcp-proxy

# 2. Verificar que Kong esté running
docker compose ps kong

# 3. Test de conectividad desde MCP-Hub
docker compose exec mcp-hub curl http://kong:8080/mcp-proxy/health

# 4. Ver logs de MCP-Proxy
docker compose logs --tail=100 mcp-proxy
```

**Soluciones:**
```bash
# Opción 1: Restart MCP-Proxy
docker compose restart mcp-proxy

# Opción 2: Restart Kong
docker compose restart kong

# Opción 3: Restart ambos
docker compose restart mcp-proxy kong

# Opción 4: Restart MCP-Hub para reconectar
docker compose restart mcp-hub
```

### Problema 2: Circuit Breaker OPEN

**Síntomas:**
- Logs MCP-Hub: `🔴 Circuit Breaker OPEN for mcp_http://kong:8080/mcp-proxy`
- Tool calls fallan con error 503
- Métrica: `mcp_circuit_breaker_state{target="mcp_..."} 1`

**Diagnóstico:**
```bash
# 1. Ver estado del circuit breaker
curl -s http://localhost:8001/metrics | grep mcp_circuit_breaker_state

# 2. Ver cuántas veces se abrió
curl -s http://localhost:8001/metrics | grep mcp_circuit_breaker_opens_total

# 3. Ver logs recientes
docker compose logs --tail=100 mcp-hub | grep "Circuit Breaker"
```

**Soluciones:**
```bash
# El circuit breaker se auto-recupera después de 30 segundos

# Opción 1: Esperar 30s para que pase a HALF-OPEN y pruebe

# Opción 2: Si el problema persiste, investigar causa raíz
docker compose logs --tail=200 mcp-proxy | grep ERROR

# Opción 3: Restart del servicio afectado
docker compose restart mcp-proxy

# Opción 4: Restart MCP-Hub para resetear circuit breaker
docker compose restart mcp-hub
```

### Problema 3: MCP-Proxy Subprocess DOWN

**Síntomas:**
- Logs MCP-Proxy: `❌ MCP subprocess died unexpectedly!`
- Health check: `"status": "unhealthy"`
- Métrica: `proxy_subprocess_status 0`

**Diagnóstico:**
```bash
# 1. Ver health status detallado
curl -s http://localhost:8002/health | jq

# 2. Ver restart count
curl -s http://localhost:8002/metrics | grep proxy_subprocess_restarts_total

# 3. Ver logs del crash
docker compose logs --tail=100 mcp-proxy | grep -A 10 "subprocess died"
```

**Soluciones:**
```bash
# Opción 1: El auto-restart debería manejarlo (esperar 60s)

# Opción 2: Si restart count > 5, restart manual
docker compose restart mcp-proxy

# Opción 3: Si el problema persiste, revisar configuración GitHub
echo $GITHUB_TOKEN  # Verificar que esté configurado

# Opción 4: Rebuild container (si hay issue de binario)
docker compose build mcp-proxy
docker compose up -d --force-recreate mcp-proxy
```

### Problema 4: Rate Limit Exceeded

**Síntomas:**
- Respuesta HTTP 429: Too Many Requests
- Headers: `X-RateLimit-Remaining: 0`
- Logs Kong: Rate limit exceeded

**Diagnóstico:**
```bash
# Ver rate limits actuales
curl -I http://localhost:8080/mcp-hub/health | grep X-RateLimit

# Ver métricas de rate limit hits
curl -s http://localhost:9090/api/v1/query?query=kong_http_status{code="429"}
```

**Soluciones:**
```bash
# Opción 1: Esperar 1 minuto para reset (window: 1 min)

# Opción 2: Ajustar rate limits en Kong (si necesario)
# Editar: services/core/api-layer/kong/kong.yml
# Cambiar: minute: 500 (por ejemplo)
# Aplicar: docker compose exec kong kong reload

# Opción 3: Identificar fuente del tráfico excesivo
docker compose logs --tail=200 kong | grep "rate limit"
```

### Problema 5: Input Validation Errors (422)

**Síntomas:**
- Respuesta HTTP 422: Unprocessable Entity
- Logs: `⚠️ Validation error for 'tool_name'`

**Diagnóstico:**
```bash
# Ver logs de validación
docker compose logs --tail=100 mcp-hub | grep "Validation error"

# Test manual con payload inválido
curl -X POST http://localhost:8001/mcp/tools/call \
  -H "Content-Type: application/json" \
  -d '{
    "name": "jira_create_issue",
    "arguments": {
      "project_key": "invalid!",
      "summary": "Test"
    }
  }' | jq
```

**Soluciones:**
- ✅ **Normal:** 422 errors son esperados para inputs inválidos
- ⚠️ **Si hay muchos:** Revisar cliente que está enviando datos malformados
- 📝 **Documentar:** Agregar ejemplos de payloads válidos para usuarios

---

## 🚨 Alertas y Respuestas

### Alerta: MCPPluginDown

**Severidad:** CRITICAL  
**Descripción:** Un plugin MCP (atlassian o github) está no disponible

**Respuesta:**
1. Verificar health checks
2. Ver logs del plugin afectado
3. Si es GitHub: Verificar MCP-Proxy subprocess
4. Si es Atlassian: Verificar tokens y conectividad
5. Restart del servicio si necesario

**Runbook:**
```bash
# 1. Identificar plugin down
curl http://localhost:8001/metrics | grep mcp_plugin_availability

# 2. Ver logs
docker compose logs --tail=100 mcp-hub | grep -i "plugin\|github\|atlassian"

# 3. Restart
docker compose restart mcp-hub
```

### Alerta: MCPHighErrorRate

**Severidad:** WARNING  
**Descripción:** Más de 5 errores por minuto en MCP-Hub

**Respuesta:**
1. Identificar tool con más errores
2. Ver logs de errores recientes
3. Verificar conectividad a servicios externos
4. Escalar si persiste

**Runbook:**
```bash
# 1. Ver errores por tool
curl -s http://localhost:8001/metrics | grep mcp_tool_errors_total

# 2. Ver logs de errores
docker compose logs --tail=200 mcp-hub | grep ERROR

# 3. Ver circuit breaker state
curl -s http://localhost:8001/metrics | grep circuit_breaker_state
```

### Alerta: MCPHighLatency

**Severidad:** WARNING  
**Descripción:** P95 latencia > 5 segundos

**Respuesta:**
1. Identificar tool lento
2. Ver métricas de latencia por tool
3. Verificar performance de servicios externos (Jira, GitHub)
4. Considerar aumentar timeouts si es operación legítima

**Runbook:**
```bash
# Ver latencias por tool
curl -s http://localhost:8001/metrics | grep mcp_request_duration_seconds

# Ver latencias en Grafana
# Dashboard: MCP Overview → Panel: Latency P95
```

---

## 🔄 Rollback Plan

### Rollback Completo

Si algo sale mal después del deployment, rollback completo:

```bash
# 1. Checkout commit anterior
git checkout <commit-previo>

# 2. Rebuild containers
docker compose build mcp-hub mcp-proxy

# 3. Restart services
docker compose up -d --force-recreate mcp-hub mcp-proxy kong

# 4. Verificar health
bash health_check_all.sh

# 5. Monitorear por 10 minutos
docker compose logs -f mcp-hub mcp-proxy
```

### Rollback Parcial (Solo Configuración Kong)

```bash
# 1. Restaurar kong.yml anterior
cp backups/kong.yml.backup services/core/api-layer/kong/kong.yml

# 2. Reload Kong
docker compose exec kong kong reload

# 3. Verificar
curl http://localhost:8001/services | jq '.data[].name'
```

### Rollback Parcial (Solo Alertas Prometheus)

```bash
# 1. Comentar mcp_alerts.yml en prometheus.yml
# rule_files:
#   - '/etc/prometheus/alerts.yml'
#   # - '/etc/prometheus/mcp_alerts.yml'  # COMMENTED

# 2. Restart Prometheus
docker compose restart prometheus

# 3. Verificar
curl http://localhost:9090/api/v1/rules
```

---

## 📊 Métricas Clave

### MCP-Hub

| Métrica | Descripción | Threshold |
|---------|-------------|-----------|
| `mcp_requests_total` | Total requests | - |
| `mcp_request_duration_seconds` | Latencia | P95 < 5s |
| `mcp_tool_errors_total` | Errores por tool | < 5/min |
| `mcp_plugin_availability` | Estado plugins | 1 (up) |
| `mcp_concurrent_requests` | Requests concurrentes | < 50 |
| `mcp_circuit_breaker_state` | Circuit breaker | 0 (closed) |

### MCP-Proxy

| Métrica | Descripción | Threshold |
|---------|-------------|-----------|
| `proxy_requests_total` | Total requests | - |
| `proxy_request_duration_seconds` | Latencia | P95 < 10s |
| `proxy_subprocess_status` | Subprocess | 1 (running) |
| `proxy_subprocess_restarts_total` | Reinicios | < 5/day |
| `proxy_concurrent_requests` | Requests concurrentes | < 20 |

### Kong

| Métrica | Descripción | Threshold |
|---------|-------------|-----------|
| `kong_http_status{code="200"}` | Requests exitosos | > 95% |
| `kong_http_status{code="429"}` | Rate limit hits | < 10/min |
| `kong_http_status{code="5xx"}` | Server errors | < 5/min |

---

## 📞 Contactos

### Equipo Responsable

- **DevOps:** [Tu equipo]
- **Backend:** [Tu equipo]
- **On-Call:** [Rotación on-call]

### Enlaces Útiles

- **Grafana:** http://localhost:3000
- **Prometheus:** http://localhost:9090
- **Kong Admin:** http://localhost:8001
- **MCP-Hub Health:** http://localhost:8001/health
- **MCP-Proxy Health:** http://localhost:8002/health

---

## 📝 Change Log

| Fecha | Versión | Cambios |
|-------|---------|---------|
| 2025-10-29 | 2.1.0 | Production Hardening completo (Fases 0-4) |
| 2025-10-29 | 1.0.0 | Runbook inicial creado |

---

**Última actualización:** 2025-10-29  
**Mantenido por:** IA Assistant  
**Versión:** 2.1.0

