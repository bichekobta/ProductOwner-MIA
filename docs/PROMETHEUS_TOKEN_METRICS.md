# Prometheus Token Tracking Metrics

## Overview

Las métricas de token tracking ahora están integradas con Prometheus para recolección y exposición automática.

## Métricas Disponibles

### 1. **llm_tokens_total** (Counter)
Total de tokens consumidos acumulados.

**Labels:**
- `model`: Nombre del modelo (gemini-2.5-flash, deepseek-chat, gpt-4o, etc)
- `agent`: Nombre del agente (architect, developer, owner)
- `provider`: Proveedor (google, deepseek, openai, groq, anthropic)
- `token_type`: Tipo de token (prompt, completion)

**Ejemplo:**
```
llm_tokens_total{model="gemini-2.5-flash", agent="architect", provider="google", token_type="prompt"} 125000
llm_tokens_total{model="gemini-2.5-flash", agent="architect", provider="google", token_type="completion"} 85000
```

### 2. **llm_request_duration_seconds** (Histogram)
Tiempo de respuesta de las peticiones LLM en segundos, con distribución de percentiles.

**Labels:**
- `model`: Nombre del modelo
- `agent`: Nombre del agente
- `provider`: Proveedor

**Buckets:** 0.1s, 0.5s, 1s, 2s, 5s, 10s, 30s

**Ejemplo:**
```
llm_request_duration_seconds_bucket{le="0.1", model="gpt-4o", agent="developer", provider="openai"} 10
llm_request_duration_seconds_bucket{le="0.5", model="gpt-4o", agent="developer", provider="openai"} 45
llm_request_duration_seconds_sum{model="gpt-4o", agent="developer", provider="openai"} 125.34
llm_request_duration_seconds_count{model="gpt-4o", agent="developer", provider="openai"} 78
```

### 3. **llm_cost_total** (Gauge)
Costo acumulado total en USD.

**Labels:**
- `model`: Nombre del modelo
- `agent`: Nombre del agente
- `provider`: Proveedor

**Ejemplo:**
```
llm_cost_total{model="gpt-4o", agent="developer", provider="openai"} 125.67
llm_cost_total{model="gemini-2.5-flash", agent="architect", provider="google"} 8.45
```

### 4. **llm_requests_total** (Counter)
Número total de peticiones LLM.

**Labels:**
- `model`: Nombre del modelo
- `agent`: Nombre del agente
- `provider`: Proveedor
- `status`: Estado (success, error)

**Ejemplo:**
```
llm_requests_total{model="gpt-4o", agent="developer", provider="openai", status="success"} 150
llm_requests_total{model="gemini-2.5-flash", agent="architect", provider="google", status="success"} 200
```

## Ubicación de Exposición

Las métricas se exponen automáticamente en el endpoint `/metrics` de cada agente:

- **Architect Agent:** `http://localhost:8200/metrics`
- **Developer Agent:** `http://localhost:8202/metrics`
- **Owner Agent:** `http://localhost:8201/metrics`

(En producción con Kubernetes/Docker Compose, estos serían los nombres de los servicios)

## Configuración de Prometheus (prometheus.yml)

Agregue los siguientes jobs a `config/prometheus/prometheus.yml`:

```yaml
  # Architect Agent - Token Metrics
  - job_name: 'architect-agent-tokens'
    static_configs:
      - targets: ['architect-agent:8200']
        labels:
          component: 'agent'
          agent_type: 'architect'
    scrape_interval: 30s
    metric_relabel_configs:
      - source_labels: [__name__]
        regex: 'llm_.*'
        action: keep

  # Developer Agent - Token Metrics
  - job_name: 'developer-agent-tokens'
    static_configs:
      - targets: ['developer-agent:8202']
        labels:
          component: 'agent'
          agent_type: 'developer'
    scrape_interval: 30s
    metric_relabel_configs:
      - source_labels: [__name__]
        regex: 'llm_.*'
        action: keep

  # Owner Agent - Token Metrics
  - job_name: 'owner-agent-tokens'
    static_configs:
      - targets: ['owner-agent:8201']
        labels:
          component: 'agent'
          agent_type: 'owner'
    scrape_interval: 30s
    metric_relabel_configs:
      - source_labels: [__name__]
        regex: 'llm_.*'
        action: keep
```

## Consultas Prometheus (PromQL) para Grafana

### Total de tokens por modelo
```promql
sum(rate(llm_tokens_total[5m])) by (model)
```

### Tokens por agente
```promql
sum(rate(llm_tokens_total[5m])) by (agent)
```

### Costo acumulado por modelo
```promql
llm_cost_total
```

### Promedio de tiempo de respuesta
```promql
histogram_quantile(0.95, rate(llm_request_duration_seconds_bucket[5m])) by (model)
```

### Tasa de peticiones por minuto
```promql
rate(llm_requests_total[1m]) by (model, agent)
```

### Costo por minuto por modelo
```promql
rate(llm_cost_total[1m]) by (model)
```

### Error rate
```promql
rate(llm_requests_total{status="error"}[1m]) / rate(llm_requests_total[1m])
```

## Dashboards en Grafana

Con Prometheus como datasource, puedes crear dashboards con:

1. **Panel 1: Tokens Totales por Modelo**
   - Métrica: `sum(llm_tokens_total) by (model)`
   - Tipo: Bar Chart o Table

2. **Panel 2: Costo Acumulado**
   - Métrica: `sum(llm_cost_total) by (model, agent)`
   - Tipo: Table o Stat

3. **Panel 3: Tiempo de Respuesta (P95)**
   - Métrica: `histogram_quantile(0.95, rate(llm_request_duration_seconds_bucket[5m])) by (model)`
   - Tipo: Time Series

4. **Panel 4: Peticiones por Minuto**
   - Métrica: `rate(llm_requests_total{status="success"}[1m]) by (model)`
   - Tipo: Time Series

5. **Panel 5: Costo en Tiempo Real**
   - Métrica: `rate(llm_cost_total[5m]) by (model)`
   - Tipo: Stat o Gauge

## Verificación Manual

Para verificar que Prometheus está recolectando las métricas:

```bash
# 1. Accede a Prometheus
curl http://localhost:9090/api/v1/query?query=llm_tokens_total

# 2. Verifica las métricas disponibles
curl http://localhost:9090/api/v1/label/__name__/values | grep llm

# 3. Consulta específica
curl http://localhost:9090/api/v1/query?query='sum(llm_tokens_total)%20by%20(model)'
```

## Pasos de Integración Completados

✅ Módulo `llm_usage_logger.py` con métricas Prometheus
✅ Import de `prometheus_client` con fallback si no está disponible
✅ Código integrado en 4 agentes (Architect, Developer, Owner)
✅ Métricas registradas en cada llamada LLM
✅ Labels configurados para agregación flexible

## Pasos Pendientes (Usuario)

⏳ Agregar jobs de scraping en `config/prometheus/prometheus.yml`
⏳ Reiniciar Prometheus: `docker compose up -d prometheus`
⏳ Crear dashboards en Grafana usando Prometheus como datasource
⏳ Configurar alertas basadas en costos o tokens

## Verificación en Prometheus UI

1. Accede a http://localhost:9090
2. Ve a **Metrics** → busca `llm_tokens_total`
3. En **Graph** → Escribe: `sum(llm_tokens_total) by (model)`
4. Click **Execute** para ver datos en tiempo real

## Notas

- Las métricas tienen fallback: si `prometheus_client` no está instalado, el logging a PostgreSQL sigue funcionando
- Las métricas NO bloquean el logging: un error en Prometheus no afecta el logging a PostgreSQL
- Los buckets del Histogram están optimizados para respuestas LLM típicas (0.1s - 30s)
- El Gauge de costos se incrementa (no reinicia), perfecto para acumulado
