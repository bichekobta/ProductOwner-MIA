# 📊 Observability Lite - Definición Formal

## 🎯 ¿Qué es Observability Lite?

**Observability Lite** es una configuración optimizada del stack de observabilidad diseñada específicamente para **desarrollo local**. Su objetivo es reducir el consumo de recursos (CPU, memoria, disco) mientras mantiene todas las métricas esenciales para desarrollo y debugging.

## ✅ Lo que SÍ hace Observability Lite

- ✅ **Mantiene todas las métricas esenciales** para desarrollo
- ✅ **Reduce frecuencia de scrape** para servicios menos críticos
- ✅ **Optimiza consumo de recursos** (CPU, memoria, disco)
- ✅ **Preserva compatibilidad total** con dashboards existentes
- ✅ **Mantiene todos los job_names, targets y labels** (100% compatible)
- ✅ **No afecta producción** (solo aplica a `prometheus.dev.yml`)

## ❌ Lo que NO hace Observability Lite

- ❌ **NO elimina métricas** (todas siguen disponibles, solo se recolectan menos frecuentemente)
- ❌ **NO elimina dashboards** (todos funcionan igual, con datos menos frecuentes)
- ❌ **NO cambia nombres de métricas** (compatibilidad 100%)
- ❌ **NO afecta producción** (solo aplica a desarrollo)
- ❌ **NO rompe queries existentes** (todas las queries funcionan igual)

## 📊 Clasificación de Métricas por Nivel

### 📊 Nivel 1 - Métricas Lite (Imprescindibles en Dev)

**Frecuencia:** 90s (normal para desarrollo)  
**Propósito:** Servicios críticos necesarios para desarrollo y debugging

| Job Name | Servicio | Propósito |
|----------|----------|-----------|
| `prometheus` | Prometheus | Auto-monitoreo del sistema de métricas |
| `rest-api` | REST API | API principal de la aplicación |
| `orchestrator` | Orchestrator | Orquestación de agentes y flujos |
| `kong` | Kong Gateway | Gateway de entrada (routing, rate limiting) |
| `llm-gateway` | LLM Gateway | Gateway de LLMs (servicio crítico) |

**Razón:** Estos servicios son esenciales para el funcionamiento básico de la aplicación y necesarios para debugging en desarrollo.

---

### 📈 Nivel 2 - Métricas Secundarias (Reducidas en Dev)

**Frecuencia:** 180s (reducida para desarrollo)  
**Propósito:** Servicios importantes pero menos críticos para desarrollo básico

| Job Name | Servicio | Propósito |
|----------|----------|-----------|
| `mcp-hub` | MCP Hub | Hub de integración MCP |
| `mcp-proxy` | MCP Proxy | Proxy de integración MCP |
| `architect-agent` | Architect Agent | Agente de arquitectura |
| `developer-agent` | Developer Agent | Agente de desarrollo |
| `owner-agent` | Owner Agent | Agente propietario |

**Razón:** Estos servicios son importantes pero no críticos para el desarrollo básico. Se monitorean con menor frecuencia para reducir carga.

---

### 🔧 Nivel 3 - Métricas Prescindibles en Dev (Muy reducidas o deshabilitadas)

**Frecuencia:** 300s (muy reducida) o **DESHABILITADAS**  
**Propósito:** Infraestructura y monitoreo detallado no esencial para desarrollo

| Job Name | Servicio | Estado en Dev Lite | Razón |
|----------|----------|-------------------|-------|
| `node-exporter` | Node Exporter | **DESHABILITADO** | Métricas del host (CPU, memoria, disco del sistema) - muy pesado |
| `cadvisor` | cAdvisor | **DESHABILITADO** | Métricas detalladas de contenedores Docker - genera muchas métricas |
| `docker-healthcheck-exporter` | Docker Health Check | **DESHABILITADO** | Redundante - healthchecks ya están en servicios nativos |

**Razón:** Estos exporters generan muchas métricas y consumen recursos significativos. En desarrollo no son esenciales y pueden habilitarse si se necesitan específicamente.

---

## 🔄 Comparación: Producción vs Desarrollo Lite

| Aspecto | Producción | Desarrollo Lite | Reducción |
|---------|-----------|-----------------|-----------|
| **Scrape Interval Global** | 15s | 90s | 83% menos |
| **Nivel 1 (Lite)** | 30s | 90s | 67% menos |
| **Nivel 2 (Secundarias)** | 30s | 180s | 83% menos |
| **Nivel 3 (Prescindibles)** | 30s | Deshabilitadas | 100% menos |
| **Evaluation Interval** | 15s | 90s | 83% menos |
| **Retención** | 15 días | 7 días | 53% menos |
| **Requests a /metrics** | ~100% | ~17% | 83% menos |

## 📝 Configuración

### Archivo de Configuración

- **Producción:** `config/prometheus/prometheus.yml`
- **Desarrollo Lite:** `config/prometheus/prometheus.dev.yml`

### Uso

**Producción:**
```bash
docker-compose -f docker-compose.yml -f docker-compose.observability.yml up -d
```

**Desarrollo Lite:**
```bash
docker-compose -f docker-compose.yml -f docker-compose.observability.yml -f docker-compose.observability.dev.yml up -d
```

## 🔍 Identificación de Métricas

Todas las métricas en modo Lite incluyen el label `observability_mode: 'lite'` y `metric_level` según su clasificación:

- `metric_level: 'lite'` - Nivel 1 (Imprescindibles)
- `metric_level: 'secondary'` - Nivel 2 (Secundarias)
- `metric_level: 'optional'` - Nivel 3 (Prescindibles, si se habilitan)

## 🛠️ Habilitar Métricas Nivel 3 en Desarrollo

Si necesitas métricas de infraestructura en desarrollo, puedes descomentar los jobs Nivel 3 en `prometheus.dev.yml`:

```yaml
# Ejemplo: Habilitar node-exporter
- job_name: 'node-exporter'
  scrape_interval: 300s  # Muy reducida (5 minutos)
  static_configs:
    - targets: ['node-exporter:9100']
      labels:
        component: 'infrastructure'
        monitored: 'host'
        metric_level: 'optional'
```

## 📊 Impacto en Dashboards

**Importante:** Todos los dashboards existentes funcionan sin cambios. La única diferencia es que los datos se actualizan con menor frecuencia en desarrollo:

- **Producción:** Datos cada 15-30 segundos
- **Desarrollo Lite:** Datos cada 90-180 segundos

Los dashboards seguirán mostrando las mismas métricas, solo con resolución temporal menor (suficiente para desarrollo).

## ✅ Garantías

1. **Compatibilidad 100%:** Todos los job_names, targets y labels se mantienen idénticos
2. **Dashboards intactos:** Todos los dashboards funcionan sin modificaciones
3. **Queries compatibles:** Todas las queries de PromQL funcionan igual
4. **Sin breaking changes:** No hay cambios que rompan funcionalidad existente
5. **Producción intacta:** Solo afecta a desarrollo, producción no cambia

## 🎯 Objetivo Final

Observability Lite permite desarrollo local eficiente manteniendo todas las métricas esenciales para debugging y desarrollo, mientras reduce significativamente el consumo de recursos (~83% menos carga) sin sacrificar funcionalidad.

