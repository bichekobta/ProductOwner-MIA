# 📊 Observabilidad DEV LITE - Guía de Uso

## 🎯 Objetivo

Stack de observabilidad ultra-ligero para desarrollo local que:
- ✅ Usa máximo 2 contenedores (solo Prometheus, Grafana opcional)
- ✅ Recolecta solo 4-5 métricas esenciales
- ✅ Deshabilita completamente exporters pesados
- ✅ **NO afecta producción** (configuración completamente separada)

## 📋 Métricas Esenciales (4-5)

El stack DEV lite recolecta únicamente estas métricas esenciales:

1. **`up`** - Salud de servicios
   - Automático: Prometheus genera `up{job="rest-api"}` = 1 si el target responde
   - Query: `up{job="rest-api"}`

2. **`http_requests_total`** - Tráfico HTTP
   - Recolectado de `rest-api:/metrics`
   - Query: `sum(rate(http_requests_total[5m])) by (status)`

3. **`http_request_duration_seconds`** - Latencia (p95)
   - Recolectado de `rest-api:/metrics`
   - Query P95: `histogram_quantile(0.95, sum(rate(http_request_duration_seconds_bucket[5m])) by (le))`

4. **Errores 5xx** - Errores HTTP
   - Derivado de `http_requests_total`
   - Query: `sum(rate(http_requests_total{status=~"5.."}[5m]))`

5. **CPU/Memoria básica** - Uso de recursos
   - De Prometheus mismo: `process_cpu_seconds_total`, `process_resident_memory_bytes`
   - Query CPU: `rate(process_cpu_seconds_total[5m])`
   - Query Memoria: `process_resident_memory_bytes`

## 🚀 Uso

### Desarrollo Local (Lite)

```bash
# Levantar stack DEV lite (solo Prometheus)
docker-compose -f docker-compose.yml -f docker-compose.observability.lite.yml --profile observability-lite up -d
```

**Características:**
- ✅ Solo 1 contenedor: Prometheus
- ✅ Scrape interval: 120s (2 minutos)
- ✅ Retención: 3 días
- ✅ Recursos: 0.25 CPU / 256MB RAM
- ✅ Solo métricas esenciales

### Producción (Completo)

```bash
# Levantar stack PROD completo (sin cambios)
docker-compose -f docker-compose.yml -f docker-compose.observability.yml --profile observability-full up -d
```

**Características:**
- ✅ Stack completo: Prometheus + Grafana + Alertmanager
- ✅ Scrape interval: 15s
- ✅ Retención: 15 días
- ✅ Recursos completos: 1 CPU / 1GB RAM (Prometheus)
- ✅ Todos los exporters activos
- ✅ **NO se ve afectado por DEV lite**

## 🏗️ Arquitectura

### DEV LITE
```
┌─────────────────┐
│   Prometheus    │  ← Solo contenedor de observabilidad
│   (Lite Mode)   │
└────────┬────────┘
         │
         ├─→ rest-api:8000/metrics (métricas HTTP)
         └─→ localhost:9090 (auto-monitoreo)
```

**Servicios monitoreados:**
- `prometheus` (auto-monitoreo) - CPU/memoria básica + up
- `rest-api` - Métricas HTTP esenciales

**Exporters deshabilitados:**
- ❌ node-exporter (métricas del host - pesado)
- ❌ cadvisor (métricas de contenedores - pesado)
- ❌ docker-healthcheck-exporter (redundante)
- ❌ alertmanager (no necesario en DEV)
- ❌ Todos los agentes (architect, developer, owner)
- ❌ MCP services (mcp-hub, mcp-proxy)
- ❌ LLM Gateway (no crítico para DEV básico)
- ❌ Kong (opcional, rest-api ya cubre métricas HTTP)

### PROD (Sin cambios)
```
┌─────────────┐    ┌──────────────┐    ┌─────────────┐
│ Prometheus  │───→│   Grafana    │    │Alertmanager│
└──────┬──────┘    └──────────────┘    └─────────────┘
       │
       ├─→ rest-api
       ├─→ orchestrator
       ├─→ mcp-hub
       ├─→ mcp-proxy
       ├─→ architect-agent
       ├─→ developer-agent
       ├─→ owner-agent
       ├─→ llm-gateway
       ├─→ kong
       ├─→ node-exporter
       ├─→ cadvisor
       └─→ docker-healthcheck-exporter
```

## 📁 Archivos

### DEV LITE
- `docker-compose.observability.lite.yml` - Stack mínimo (solo Prometheus)
- `config/prometheus/prometheus.lite.yml` - Configuración con solo métricas esenciales
- Volumen: `prometheus-data-lite` (separado de PROD)

### PROD (Sin cambios)
- `docker-compose.observability.yml` - Stack completo
- `config/prometheus/prometheus.yml` - Configuración completa
- Volumen: `prometheus-data` (producción)

## ✅ Garantías

### PROD NO se ve afectado
- ✅ Usa `prometheus.yml` (producción)
- ✅ Usa volumen `prometheus-data` (producción)
- ✅ Usa profile `observability-full` (producción)
- ✅ Configuración completamente separada

### DEV LITE es independiente
- ✅ Usa `prometheus.lite.yml` (desarrollo lite)
- ✅ Usa volumen `prometheus-data-lite` (desarrollo lite)
- ✅ Usa profile `observability-lite` (desarrollo lite)
- ✅ Solo 1 contenedor (Prometheus)
- ✅ Sin exporters pesados

## 🔗 Accesos

- **Prometheus (DEV lite)**: http://localhost:9090
- **Prometheus (PROD)**: http://localhost:9090 (mismo puerto, pero contenedor diferente)

**Nota:** Si necesitas ambos corriendo simultáneamente, cambia el puerto en `docker-compose.observability.lite.yml`:
```yaml
ports:
  - "9091:9090"  # Puerto diferente para DEV lite
```

## 📊 Comparación

| Característica | PROD | DEV LITE |
|----------------|------|----------|
| Contenedores | Prometheus + Grafana + Alertmanager | Solo Prometheus |
| Scrape interval | 15s | 120s |
| Retención | 15 días | 3 días |
| CPU (Prometheus) | 1.0 | 0.25 |
| Memoria (Prometheus) | 1GB | 256MB |
| Servicios monitoreados | 13+ | 2 |
| Exporters | Todos activos | Todos deshabilitados |
| Métricas | Completas | Solo esenciales (4-5) |

## 🎯 Decisiones de Diseño

### ¿Por qué solo Prometheus?
- Máximo 2 contenedores requerido
- Grafana es opcional (solo si es estrictamente necesario)
- Prometheus UI permite queries básicas suficientes para DEV

### ¿Por qué solo rest-api?
- Cubre todas las métricas HTTP esenciales
- Es el servicio más crítico para desarrollo
- Evita sobrecarga de múltiples servicios

### ¿Por qué deshabilitar exporters?
- node-exporter y cadvisor son pesados (muchas métricas)
- No esenciales para desarrollo básico
- Reducen significativamente el consumo de recursos

### ¿Por qué volumen separado?
- Evita interferencia con datos de PROD
- Permite limpieza independiente
- Facilita pruebas sin riesgo

## 🔧 Troubleshooting

### Prometheus no inicia
```bash
# Verificar logs
docker logs ia-factory-prometheus-lite

# Verificar configuración
docker exec ia-factory-prometheus-lite promtool check config /etc/prometheus/prometheus.lite.yml
```

### Métricas no aparecen
```bash
# Verificar que rest-api esté corriendo
docker ps | grep rest-api

# Verificar que rest-api exponga /metrics
curl http://localhost:8000/metrics
```

### Conflicto de puertos
Si PROD y DEV lite corren simultáneamente, cambiar puerto en `docker-compose.observability.lite.yml`:
```yaml
ports:
  - "9091:9090"  # Puerto diferente
```

## 📚 Referencias

- [Prometheus Documentation](https://prometheus.io/docs/)
- [OBSERVABILITY_SETUP.md](./OBSERVABILITY_SETUP.md) - Stack completo
- [OBSERVABILITY_README.md](../../OBSERVABILITY_README.md) - Guía rápida
