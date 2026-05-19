# 📊 Observabilidad Unificada - Métricas Esenciales

## 🎯 Objetivo

Configuración unificada de observabilidad que usa las **mismas métricas** en PROD y DEV, diferenciándose solo en la frecuencia de scrape.

## 📋 Métricas Observabilidad Lite (14 métricas)

### 🧠 Estado del Sistema

#### `system_status` (gauge)
- **Valores:** 0 = down, 1 = healthy, 2 = degraded
- **Qué mide:** Estado global del sistema según el orchestrator
- **Exposición:** `orchestrator:/metrics`
- **Query Prometheus:** `system_status`

#### `using_fallback` (gauge)
- **Valores:** 0 = false, 1 = true
- **Qué mide:** Si el sistema está operando en modo fallback (config incompleta)
- **Exposición:** `orchestrator:/metrics`
- **Query Prometheus:** `using_fallback`

### 🤖 Agentes

#### `agent_owner_up` (gauge)
- **Valores:** 0 = down, 1 = up
- **Qué mide:** Disponibilidad del owner-agent (agente crítico en dev)
- **Exposición:** `owner-agent:/metrics`
- **Query Prometheus:** `agent_owner_up`

#### `agents_up_total` (gauge)
- **Unidad:** cantidad
- **Qué mide:** Número de agentes activos
- **Exposición:** `owner-agent:/metrics` o `orchestrator:/metrics`
- **Query Prometheus:** `agents_up_total`

#### `agents_down_total` (gauge)
- **Unidad:** cantidad
- **Qué mide:** Número de agentes no disponibles
- **Exposición:** `owner-agent:/metrics` o `orchestrator:/metrics`
- **Query Prometheus:** `agents_down_total`

### ⏱️ Latencia Básica

#### `orchestrator_request_duration_ms` (gauge)
- **Unidad:** milisegundos (ms)
- **Qué mide:** Tiempo promedio de respuesta del orchestrator
- **Exposición:** `orchestrator:/metrics`
- **Query Prometheus:** `orchestrator_request_duration_ms`

#### `rest_api_request_duration_ms` (gauge)
- **Unidad:** milisegundos (ms)
- **Qué mide:** Tiempo promedio de respuesta del REST API
- **Exposición:** `rest-api:/metrics`
- **Query Prometheus:** `rest_api_request_duration_ms`

### ❌ Errores

#### `orchestrator_errors_total` (counter)
- **Unidad:** eventos
- **Qué mide:** Número total de errores en el orchestrator
- **Exposición:** `orchestrator:/metrics`
- **Query Prometheus:** `rate(orchestrator_errors_total[5m])`

#### `rest_api_errors_total` (counter)
- **Unidad:** eventos
- **Qué mide:** Número total de errores en el REST API
- **Exposición:** `rest-api:/metrics`
- **Query Prometheus:** `rate(rest_api_errors_total[5m])`

### 🔌 Dependencias Críticas

#### `vector_service_reachable` (gauge)
- **Valores:** 0 = no, 1 = sí
- **Qué mide:** Si el vector-service es alcanzable
- **Exposición:** `vector-service:/metrics` o `orchestrator:/metrics`
- **Query Prometheus:** `vector_service_reachable`

#### `llm_service_reachable` (gauge)
- **Valores:** 0 = no, 1 = sí
- **Qué mide:** Disponibilidad de al menos un servicio LLM (Gemini/Groq/Anthropic)
- **Exposición:** `llm-service:/metrics` o `orchestrator:/metrics`
- **Query Prometheus:** `llm_service_reachable`

### 💻 Recursos (Mínimo Indispensable)

#### `container_cpu_usage_percent` (gauge)
- **Unidad:** porcentaje (%)
- **Qué mide:** Uso de CPU por contenedor core
- **Exposición:** `cadvisor:/metrics` (o derivado de `process_cpu_seconds_total`)
- **Query Prometheus:** `container_cpu_usage_percent`

#### `container_memory_usage_mb` (gauge)
- **Unidad:** megabytes (MB)
- **Qué mide:** Consumo de memoria por contenedor core
- **Exposición:** `cadvisor:/metrics` (o derivado de `process_resident_memory_bytes`)
- **Query Prometheus:** `container_memory_usage_mb`

### ⚠️ Eventos Relevantes

#### `fallback_activations_total` (counter)
- **Unidad:** eventos
- **Qué mide:** Cuántas veces el sistema entró en modo fallback
- **Exposición:** `orchestrator:/metrics`
- **Query Prometheus:** `fallback_activations_total`

#### `agent_restart_total` (counter)
- **Unidad:** eventos
- **Qué mide:** Reinicios de agentes en el entorno local
- **Exposición:** `owner-agent:/metrics` o `orchestrator:/metrics`
- **Query Prometheus:** `agent_restart_total`

## 🏗️ Arquitectura

### Servicios Monitoreados (4-5)

1. **prometheus** (auto-monitoreo)
   - Métricas: `up`, `process_cpu_seconds_total`, `process_resident_memory_bytes`

2. **orchestrator** (orquestación)
   - Métricas: `system_status`, `using_fallback`, `orchestrator_request_duration_ms`, `orchestrator_errors_total`, `fallback_activations_total`

3. **rest-api** (API principal)
   - Métricas: `rest_api_request_duration_ms`, `rest_api_errors_total`

4. **owner-agent** (agente crítico)
   - Métricas: `agent_owner_up`, `agents_up_total`, `agents_down_total`, `agent_restart_total`

5. **vector-service** (dependencia crítica)
   - Métricas: `vector_service_reachable`

6. **llm-service** (dependencia crítica)
   - Métricas: `llm_service_reachable`

7. **cadvisor** (recursos - opcional en DEV)
   - Métricas: `container_cpu_usage_percent`, `container_memory_usage_mb`

## ⚙️ Configuración

### PROD vs DEV

| Aspecto | PROD | DEV |
|---------|------|-----|
| **Archivo** | `prometheus.yml` | `prometheus.lite.yml` |
| **Scrape interval global** | 15s | 120s |
| **Scrape interval servicios** | 30s | 120s |
| **Métricas** | ✅ Mismas 14 métricas | ✅ Mismas 14 métricas |
| **Servicios** | ✅ Mismos servicios | ✅ Mismos servicios |
| **cAdvisor** | ✅ Activo | ⚠️ Opcional |

### Archivos de Configuración

- **PROD:** `config/prometheus/prometheus.yml`
- **DEV:** `config/prometheus/prometheus.lite.yml`
- **Unificado (referencia):** `config/prometheus/prometheus.unified.yml`

## 📊 Dashboard de Grafana

**Archivo:** `config/grafana/dashboards/observability-lite.json`

**Paneles:**
1. 🧠 System Status (gauge con colores)
2. ⚠️ Using Fallback (gauge con colores)
3. 🤖 Owner Agent (gauge con colores)
4. 🤖 Agents Status (timeseries: up vs down)
5. ⏱️ Request Duration (timeseries: orchestrator + REST API)
6. ❌ Errors Rate (timeseries: orchestrator + REST API)
7. 🔌 Vector Service (gauge con colores)
8. 🔌 LLM Service (gauge con colores)
9. 💻 CPU Usage (timeseries por contenedor)
10. 💻 Memory Usage (timeseries por contenedor)
11. ⚠️ Events (timeseries: fallback activations + agent restarts)

## 🔧 Implementación de Métricas

### Ejemplo en Python (FastAPI)

```python
from prometheus_client import Gauge, Counter

# Estado del sistema
system_status = Gauge('system_status', 'System status: 0=down, 1=healthy, 2=degraded')
using_fallback = Gauge('using_fallback', 'Fallback mode: 0=false, 1=true')

# Agentes
agent_owner_up = Gauge('agent_owner_up', 'Owner agent status: 0=down, 1=up')
agents_up_total = Gauge('agents_up_total', 'Number of active agents')
agents_down_total = Gauge('agents_down_total', 'Number of inactive agents')

# Latencia
orchestrator_request_duration_ms = Gauge('orchestrator_request_duration_ms', 'Orchestrator request duration in ms')
rest_api_request_duration_ms = Gauge('rest_api_request_duration_ms', 'REST API request duration in ms')

# Errores
orchestrator_errors_total = Counter('orchestrator_errors_total', 'Total orchestrator errors')
rest_api_errors_total = Counter('rest_api_errors_total', 'Total REST API errors')

# Dependencias
vector_service_reachable = Gauge('vector_service_reachable', 'Vector service reachable: 0=no, 1=yes')
llm_service_reachable = Gauge('llm_service_reachable', 'LLM service reachable: 0=no, 1=yes')

# Recursos (de cAdvisor o derivados)
container_cpu_usage_percent = Gauge('container_cpu_usage_percent', 'Container CPU usage %')
container_memory_usage_mb = Gauge('container_memory_usage_mb', 'Container memory usage in MB')

# Eventos
fallback_activations_total = Counter('fallback_activations_total', 'Total fallback activations')
agent_restart_total = Counter('agent_restart_total', 'Total agent restarts')
```

## ✅ Garantías

- ✅ **PROD y DEV usan las MISMAS métricas**
- ✅ **Solo cambia la frecuencia de scrape** (15s vs 120s)
- ✅ **Mismos servicios monitoreados**
- ✅ **Mismos labels y estructura**
- ✅ **Compatibilidad total con dashboards**
- ✅ **Dashboard único para ambos ambientes**

## 🚀 Uso

### Producción

```bash
docker-compose -f docker-compose.yml -f docker-compose.observability.yml --profile observability-full up -d
```

**Dashboard:** http://localhost:3001/d/observability-lite

### Desarrollo

```bash
docker-compose -f docker-compose.yml -f docker-compose.observability.lite.yml --profile observability-lite up -d
```

**Dashboard:** http://localhost:3001/d/observability-lite (si Grafana está activo)

## 📝 Resumen Ejecutivo

- **Total métricas:** 14
- **Servicios observados:** 4-5
- **Cardinalidad:** Baja
- **Objetivo:** Estabilidad, no análisis forense
- **Contexto:** Desarrollo local y producción
- **Unificación:** ✅ PROD y DEV usan las mismas métricas
