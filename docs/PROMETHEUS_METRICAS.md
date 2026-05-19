# 📊 Prometheus - Guía Completa de Métricas

## 🎯 ¿Qué es Prometheus?

Prometheus es un **sistema de monitoreo y alertas** que:
- **Recolecta métricas** de tus servicios automáticamente
- **Almacena datos** en una base de datos de series temporales
- **Evalúa alertas** basadas en reglas
- **Expone datos** vía API para visualización (Grafana)

---

## 📍 Acceso

| Componente | URL | Puerto |
|---|---|---|
| **Prometheus UI** | http://localhost:9090 | 9090 |
| **Prometheus API** | http://localhost:9090/api/v1 | 9090 |
| **Desde Grafana** | http://grafana:3000 | Grafana ya lo tiene configurado |

---

## 🔍 Servicios Monitoreados

### ✅ Servicios ACTIVOS (Recolectando datos)

```
┌─────────────────────────────────────────────────────────┐
│ SERVICIO              │ HOST:PUERTO       │ INTERVALO   │
├─────────────────────────────────────────────────────────┤
│ REST API              │ rest-api:8000     │ 30s         │
│ Kong (API Gateway)    │ kong:8090         │ 15s         │
│ MCP Hub               │ mcp-hub:8001      │ 30s         │
│ MCP Proxy             │ mcp-proxy:8002    │ 30s         │
│ Orchestrator          │ orchestrator:8100 │ 30s         │
│ Prometheus            │ localhost:9090    │ 15s         │
└─────────────────────────────────────────────────────────┘
``` 

### ❌ Servicios INACTIVOS (No disponibles)

```
┌──────────────────────────────────────────────────┐
│ SERVICIO           │ RAZÓN                       │
├──────────────────────────────────────────────────┤
│ Architect Agent    │ No está levantado           │
│ Developer Agent    │ No está levantado           │
│ LLM Gateway        │ No está levantado           │
└──────────────────────────────────────────────────┘
```

---

## 📈 Métricas Disponibles (283 Total)

### 1️⃣ Métricas de Go Runtime (Todos los servicios)

Estas métricas vienen automáticamente de cualquier servicio escrito en Go:

```
go_goroutines                          # Número de goroutines activas
go_memstats_alloc_bytes                # Bytes asignados en memoria
go_memstats_heap_alloc_bytes           # Bytes en el heap
go_memstats_heap_inuse_bytes           # Bytes en uso en el heap
go_memstats_heap_idle_bytes            # Bytes libres en el heap
go_gc_duration_seconds                 # Duración de garbage collection
go_threads                             # Número de threads en SO
process_cpu_seconds_total              # CPU usado (segundos)
process_resident_memory_bytes          # Memoria resident del proceso
process_virtual_memory_bytes           # Memoria virtual
process_open_fds                       # File descriptors abiertos
```

**Ejemplo de consulta:**
```promql
go_goroutines{job="rest-api"}
```

---

### 2️⃣ Métricas HTTP (REST API, Kong, MCP)

```
http_requests_total                    # Total de requests HTTP
  └─ labels: method, path, status

http_request_duration_seconds          # Latencia de requests (histograma)
  └─ labels: method, path, status
  └─ buckets: 0.005, 0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1, 2.5, 5, 10

http_request_size_bytes                # Tamaño de request
http_response_size_bytes               # Tamaño de response
http_requests_in_progress              # Requests en progreso
```

**Ejemplos de consultas:**
```promql
# Rate de requests por segundo en los últimos 5 minutos
rate(http_requests_total[5m])

# Requests que fallaron (status >= 400)
http_requests_total{status=~"4..|5.."}

# Latencia p95 de las requests
histogram_quantile(0.95, rate(http_request_duration_seconds_bucket[5m]))

# Requests por método y endpoint
sum by (method, path) (rate(http_requests_total[5m]))
```

---

### 3️⃣ Métricas de Contenedores (Docker)

```
container_memory_usage_bytes           # Memoria usada por contenedor
container_memory_limit_bytes           # Límite de memoria
container_memory_working_set_bytes     # Working set de memoria
container_cpu_usage_seconds_total      # CPU usado
container_network_transmit_bytes_total # Bytes enviados
container_network_receive_bytes_total  # Bytes recibidos
container_fs_usage_bytes               # Uso del filesystem
```

---

### 4️⃣ Métricas de Base de Datos (PostgreSQL)

Si está configurado:

```
pg_stat_database_tup_fetched           # Filas fetched
pg_stat_database_tup_inserted          # Filas insertadas
pg_stat_database_tup_updated           # Filas actualizadas
pg_stat_database_tup_deleted           # Filas eliminadas
pg_stat_database_deadlocks             # Deadlocks detectados
pg_stat_database_xact_rollback         # Transacciones rollbacked
```

---

### 5️⃣ Métricas de Kong

```
kong_http_requests_total               # Requests a Kong
kong_upstream_target_health            # Salud de targets upstream
kong_kong_memory_lua_shared_dict_bytes  # Memoria Lua
kong_service_request_size_sum          # Tamaño de requests
kong_service_response_size_sum         # Tamaño de responses
kong_datastore_reachable                # ¿Datastore accesible?
```

---

### 6️⃣ Métricas Personalizadas (Si están implementadas)

```
mcp_requests_total                     # Requests MCP
mcp_processing_duration_seconds        # Duración procesamiento MCP
ai_factory_agents_active               # Agentes activos
ai_factory_workspace_size_bytes        # Tamaño del workspace
```

---

## ⚡ Alertas Activas

Prometheus está evaluando **reglas de alerta** cada 15 segundos:

### Archivo: `/etc/prometheus/alerts.yml`
```yaml
- Alertas generales del sistema
- CPU alta
- Memoria alta
- Servicios caídos
- Disco lleno
```

### Archivo: `/etc/prometheus/mcp_alerts.yml`
```yaml
- Alertas específicas del MCP
- Hub no disponible
- Proxy saturado
- Errores de procesamiento
```

**Ver alertas activas:**
```bash
# Via API
curl http://localhost:9090/api/v1/alerts | jq

# Via UI
Navega a http://localhost:9090/alerts
```

---

## 🔧 Configuración Actual

**Archivo:** `/home/apiux-dev-ia/apps/ai-factory-dev/config/prometheus/prometheus.yml`

```yaml
global:
  scrape_interval: 15s          # Cada 15 segundos pregunta "¿cómo estás?"
  evaluation_interval: 15s      # Evalúa alertas cada 15 segundos

scrape_configs:
  - job_name: 'rest-api'
    scrape_interval: 30s
    static_configs:
      - targets: ['rest-api:8000']
        labels:
          component: 'api'
          layer: 'api-layer'
  
  - job_name: 'kong'
    scrape_interval: 15s
    static_configs:
      - targets: ['kong:8090']
        labels:
          component: 'gateway'
```

---

## 📊 Ejemplos de Queries (PromQL)

### 1. Rate de Errores HTTP

```promql
sum(rate(http_requests_total{status=~"5.."}[5m])) by (job)
```

Muestra: **requests con error 500+ por segundo, agrupados por servicio**

---

### 2. Latencia P99 por Servicio

```promql
histogram_quantile(0.99, sum(rate(http_request_duration_seconds_bucket[5m])) by (job, le))
```

Muestra: **El percentil 99 de latencia, para saber cuánto tarda el 99% de requests**

---

### 3. Uso de Memoria por Contenedor

```promql
container_memory_usage_bytes / 1024 / 1024
```

Muestra: **Memoria en MB por cada servicio**

---

### 4. CPU usado en los últimos 5 minutos

```promql
rate(process_cpu_seconds_total[5m]) * 100
```

Muestra: **Porcentaje de CPU**

---

### 5. Requests por segundo por método HTTP

```promql
sum(rate(http_requests_total[1m])) by (method)
```

Muestra: **GET, POST, PUT, DELETE requests/seg**

---

### 6. ¿Qué servicio está caído?

```promql
up{job!="prometheus"} == 0
```

Muestra: **Solo servicios con health = DOWN**

---

### 7. Crecimiento del dataset de Prometheus

```promql
prometheus_tsdb_symbol_table_size_bytes
```

Muestra: **Cuánto espacio ocupa la base de datos de Prometheus**

---

## 🎛️ Cómo Acceder a las Métricas

### Opción 1: UI de Prometheus (Recomendado para explorar)

```
http://localhost:9090
```

Pasos:
1. Abre el navegador
2. Ve a la URL
3. Click en "Graph"
4. Escribe una métrica (ej: `go_goroutines`)
5. Click "Execute"

---

### Opción 2: API REST de Prometheus

```bash
# Obtener lista de todas las métricas disponibles
curl http://localhost:9090/api/v1/label/__name__/values

# Ejecutar una query
curl 'http://localhost:9090/api/v1/query?query=up'

# Ejecutar query en un rango de tiempo
curl 'http://localhost:9090/api/v1/query_range?query=up&start=1640361600&end=1640448000&step=3600'
```

---

### Opción 3: Grafana (Mejor para visualización)

```
http://localhost:3001
```

Grafana ya tiene Prometheus configurado como datasource. Solo:
1. Crea un dashboard
2. Añade un panel
3. Selecciona datasource "Prometheus"
4. Escribe tu query PromQL

---

## 📈 Dashboard Recomendado

En Grafana hay dashboards pre-construidos:

1. **Node Exporter Full** - Métricas del sistema
2. **Prometheus** - Salud de Prometheus mismo
3. **HTTP Requests** - Análisis HTTP (si existe)

---

## 🐛 Troubleshooting

### ❓ No veo métricas de un servicio

```bash
# 1. Verifica si el servicio está UP
curl http://localhost:9090/api/v1/targets | jq '.data.activeTargets[] | {job: .labels.job, health: .health}'

# 2. Verifica si el endpoint /metrics es accesible
curl http://rest-api:8000/metrics

# 3. Mira los logs de Prometheus
docker logs ia-factory-prometheus
```

---

### ❓ Las alertas no se están evaluando

```bash
# Verifica si hay alertas configuradas
curl http://localhost:9090/api/v1/rules | jq

# Mira si hay errores en los archivos de reglas
docker exec ia-factory-prometheus cat /etc/prometheus/alerts.yml
```

---

### ❓ Prometheus usa demasiada memoria

```bash
# Reduce el scrape_interval en prometheus.yml
# Aumenta el tiempo de retención (por defecto 15 días)
# Comprime la base de datos
docker exec ia-factory-prometheus promtool query instant 'prometheus_tsdb_symbol_table_size_bytes'
```

---

## 📚 Recursos Útiles

| Recurso | URL |
|---------|-----|
| Documentación PromQL | https://prometheus.io/docs/prometheus/latest/querying/basics/ |
| Funciones PromQL | https://prometheus.io/docs/prometheus/latest/querying/functions/ |
| Métrica Go | https://golang.org/pkg/runtime/metrics/ |
| Ejemplo Queries | https://prometheus.io/docs/prometheus/latest/querying/examples/ |

---

## 🔄 Flujo de Datos

```
┌─────────────────────┐
│  Tus Servicios      │  (REST API, Kong, MCP, etc)
│ :8000, :8001, etc   │
└──────────┬──────────┘
           │ (Exponen /metrics)
           │
┌──────────▼──────────┐
│  Prometheus         │  Scraping cada 15-30s
│  :9090              │  Storage en TSDB
└──────────┬──────────┘
           │
      ┌────┴────┐
      │          │
      ▼          ▼
┌──────────┐  ┌──────────┐
│ Grafana  │  │ Alertas  │
│ :3001    │  │ Manager  │
└──────────┘  └──────────┘
```

---

## 💡 Tips

1. **Para debugging rápido**: Usa `http://localhost:9090/graph` y copia el URL con tu query
2. **Para alertas**: Añade labels importantes (`job`, `instance`, `severity`)
3. **Para performance**: Usa `rate()` y `histogram_quantile()` para suavizar datos
4. **Para trending**: Usa `increase()` para ver cambios en periodos largos

---

**Última actualización:** 22 de Diciembre 2025  
**Estado:** ✅ Prometheus activo y recolectando datos
