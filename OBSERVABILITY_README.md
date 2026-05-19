# 📊 Observabilidad - Guía Rápida

## 🚀 Inicio Rápido

### Producción (Sin Observabilidad)
```bash
docker-compose -f docker-compose.yml -f docker-compose.prod.yml up -d
```

### Producción (Con Observabilidad Completa)
```bash
docker-compose -f docker-compose.yml -f docker-compose.prod.yml -f docker-compose.prod.observability.yml up -d
```

**Características:**
- ✅ Prometheus + Grafana
- ✅ **14 métricas esenciales unificadas**
- ✅ Scrape interval: 15s
- ✅ Retención: 15 días
- ✅ Recursos: 1 CPU / 1GB RAM (Prometheus), 0.5 CPU / 512MB RAM (Grafana)

**Dashboard:** http://localhost:3001/d/observability-lite

### Desarrollo (Sin Observabilidad)
```bash
docker-compose -f docker-compose.yml -f docker-compose.dev.yml up -d
```

### Desarrollo (Con Observabilidad Lite) ⭐
```bash
docker-compose -f docker-compose.yml -f docker-compose.dev.yml -f docker-compose.dev.observability.yml up -d
```

**Características:**
- ✅ Solo Prometheus (1 contenedor)
- ✅ **14 métricas esenciales unificadas** (mismas que PROD)
- ✅ Scrape interval: 120s (vs 15s en PROD)
- ✅ Retención: 3 días
- ✅ Recursos mínimos: 0.25 CPU / 256MB RAM

**Métricas esenciales (14):**
- 🧠 Estado: `system_status`, `using_fallback`
- 🤖 Agentes: `agent_owner_up`, `agents_up_total`, `agents_down_total`
- ⏱️ Latencia: `orchestrator_request_duration_ms`, `rest_api_request_duration_ms`
- ❌ Errores: `orchestrator_errors_total`, `rest_api_errors_total`
- 🔌 Dependencias: `vector_service_reachable`, `llm_service_reachable`
- 💻 Recursos: `container_cpu_usage_percent`, `container_memory_usage_mb`
- ⚠️ Eventos: `fallback_activations_total`, `agent_restart_total`

**Dashboard:** http://localhost:3001/d/observability-lite (si Grafana está activo)

## 📋 Archivos

### Producción
- `docker-compose.prod.yml` - Configuración PROD sin observabilidad
- `docker-compose.prod.observability.yml` - Stack completo de observabilidad PROD
- `config/prometheus/prometheus.yml` - Configuración Prometheus PROD

### Desarrollo
- `docker-compose.dev.yml` - Configuración DEV sin observabilidad
- `docker-compose.dev.observability.yml` - Stack lite de observabilidad DEV
- `config/prometheus/prometheus.lite.yml` - Configuración Prometheus DEV (métricas esenciales)

## ✅ Garantías

- ✅ **PROD NO se ve afectado**: Configuración completamente separada
- ✅ **DEV LITE independiente**: Volumen y configuración propios
- ✅ **Métricas PROD**: Mismos job_names, targets, labels
- ✅ **Volúmenes PROD**: Mismos nombres y paths (`prometheus-data`, `grafana-data`)
- ✅ **Dashboards PROD**: Compatibilidad 100% con existentes
- ✅ **Producción**: Funcionalmente idéntica al estado actual

## 🔗 Accesos

- **Prometheus (PROD)**: http://localhost:9090
- **Prometheus (DEV lite)**: http://localhost:9090 (mismo puerto, contenedor diferente)
- **Grafana (PROD)**: http://localhost:3001

**Nota:** Si necesitas PROD y DEV lite simultáneamente, cambia el puerto en `docker-compose.observability.lite.yml` a `9091:9090`.

## 📚 Documentación Completa

- [`docs/operations/OBSERVABILITY_SETUP.md`](docs/operations/OBSERVABILITY_SETUP.md) - Stack completo
- [`docs/operations/OBSERVABILITY_DEV_LITE.md`](docs/operations/OBSERVABILITY_DEV_LITE.md) - DEV Lite (nuevo) ⭐
- [`docs/operations/OBSERVABILITY_UNIFIED_METRICS.md`](docs/operations/OBSERVABILITY_UNIFIED_METRICS.md) - Métricas unificadas (PROD y DEV) ⭐

