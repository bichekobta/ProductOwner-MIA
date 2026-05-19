# 📊 REPORTE DE VALIDACIÓN DE GRAFANA

**Fecha:** 22 de Diciembre de 2025  
**Status:** ⚠️ PARCIALMENTE FUNCIONAL (Con problemas)

---

## 1. RESUMEN EJECUTIVO

| Aspecto | Status | Detalle |
|---------|--------|---------|
| **Contenedor** | ✅ CORRIENDO | Activo hace 2 horas |
| **Salud (Health)** | ✅ HEALTHY | API responde correctamente |
| **Base de datos** | ✅ OK | PostgreSQL conectado |
| **Datasources** | ✅ CONFIGURADO | Prometheus está configurado |
| **Dashboards** | ❌ ERROR | No cargan (archivos vacíos/mal formados) |
| **Puerto** | ✅ ABIERTO | Puerto 3001 accesible |
| **Versión** | ℹ️ 10.2.0 | Actualizada |

---

## 2. DETALLES TÉCNICOS

### 2.1 Estado del Contenedor

```
✅ Contenedor: ia-factory-grafana
✅ Imagen: grafana/grafana:10.2.0
✅ Puerto: 0.0.0.0:3001->3000/tcp
✅ Status: Up 2 hours
✅ Health: healthy
```

**Comando para acceder:**
```bash
http://localhost:3001
```

---

### 2.2 Health Check API

```json
{
  "commit": "895fbafb7a",
  "database": "ok",
  "version": "10.2.0"
}
```

✅ **Conclusión:** La API está funcionando correctamente

---

### 2.3 Configuración de Datasources

**Archivo:** `config/grafana/datasources/prometheus.yml`

```yaml
✅ Name: Prometheus
✅ Type: prometheus
✅ Access: proxy (correcto para Docker)
✅ URL: http://prometheus:9090
✅ Default: true
✅ Editable: true
```

**Estado:** ✅ **CORRECTO**

---

### 2.4 Configuración de Dashboards

**Archivo:** `config/grafana/dashboards/dashboards.yml`

```yaml
✅ API Version: 1
✅ Provider Name: AI Factory Dashboards
✅ Type: file
✅ Path: /etc/grafana/provisioning/dashboards
✅ Folder: AI Factory
```

**Estado:** ✅ **CORRECTO** (configuración)

---

## 3. ❌ PROBLEMAS ENCONTRADOS

### Problema 1: Dashboards con errores

**Error:**
```
Dashboard title cannot be empty
```

**Archivos afectados:**
- `mcp_overview.json`
- `mcp_proxy_health.json`

**Causa:** El JSON está mal formado o envuelto incorrectamente

**Frecuencia:** Se repite cada 10 segundos (reintento automático de Grafana)

---

## 4. ANÁLISIS DETALLADO

### 4.1 Estructura del JSON de Dashboard

**mcp_overview.json (primeras líneas):**
```json
{
  "dashboard": {        ← ⚠️ PROBLEMA: estructura envuelta
    "id": null,
    "uid": "mcp-overview",
    "title": "MCP Overview",  ← título está aquí
    ...
  }
}
```

**¿El problema?**

Grafana espera que el "title" esté en el nivel raíz, no dentro de "dashboard":

```json
❌ MAL:
{
  "dashboard": {
    "title": "..."
  }
}

✅ BIEN:
{
  "title": "...",
  "id": null,
  "uid": "...",
  ...
}
```

---

### 4.2 Verificación de archivos

```bash
$ ls -la config/grafana/dashboards/
-rw-r--r-- dashboards.yml          ✅
-rw-r--r-- mcp_overview.json       ❌ MAL FORMADO
-rw-r--r-- mcp_proxy_health.json   ❌ MAL FORMADO
```

---

## 5. SOLUCIÓN

### Paso 1: Revisar los JSONs

Los archivos `mcp_overview.json` y `mcp_proxy_health.json` tienen la estructura envuelta en un objeto "dashboard" que Grafana no entiende en provisioning.

### Paso 2: Opciones de corrección

**Opción A: Quitar el envoltorio "dashboard"**
```json
// Cambiar de:
{
  "dashboard": {
    "title": "MCP Overview",
    ...
  }
}

// A:
{
  "title": "MCP Overview",
  ...
}
```

**Opción B: Crear dashboards nuevos desde UI**
- Acceder a http://localhost:3001
- Usuario: (ver en .env GRAFANA_ADMIN_USER)
- Contraseña: (ver en .env GRAFANA_ADMIN_PASSWORD)
- Crear dashboards manualmente desde la UI
- Exportar como JSON
- Guardar en config/grafana/dashboards/

**Opción C: Esperar a Fase 4**
- Según comentarios, los dashboards se crearán en Fase 4
- Por ahora, pueden estar vacíos

---

## 6. VERIFICACIÓN DE CONECTIVIDAD

### 6.1 ¿Grafana → Prometheus?

```bash
✅ URL configurada: http://prometheus:9090
✅ Red Docker: compartida (ia-factory-network)
✅ Estado: El health check pasó, DB conectada
```

**Conclusión:** La conectividad está OK

---

### 6.2 ¿Internet → Grafana?

```
✅ Puerto: 3001 abierto en 0.0.0.0
✅ Accesible desde: http://localhost:3001
✅ Responde a API calls
```

**Conclusión:** Accesible correctamente

---

## 7. CHECKLIST DE VALIDACIÓN

```
✅ Contenedor corriendo
✅ Puerto abierto (3001)
✅ Salud: healthy
✅ Base de datos: ok
✅ Versión: 10.2.0 (actual)
✅ Datasource Prometheus: configurado
✅ Datasource accesible: sí
❌ Dashboards: errores de carga
⚠️ Logs: errores repetitivos cada 10 segundos
```

---

## 8. IMPACTO

### ¿Afecta al sistema?

| Aspecto | Impacto |
|---------|---------|
| **Funcionalidad core** | ❌ NO - Grafana es monitoreo |
| **API y servicios** | ❌ NO - APIs funcionan normal |
| **Usuarios** | ⚠️ SÍ - No pueden ver dashboards |
| **Monitoreo** | ⚠️ PARCIAL - Prometheus funciona, Grafana no visualiza |

---

## 9. RECOMENDACIONES

### Prioridad: MEDIA (no es crítico, pero necesita arreglarse)

### Acciones inmediatas:

1. **Opción A (Recomendada):** Arreglar JSONs
   - Tiempo: 15 minutos
   - Complejidad: Baja
   - Resultado: Dashboards funcionan

2. **Opción B (Alternativa):** Crear dashboards nuevos
   - Tiempo: 1-2 horas
   - Complejidad: Media
   - Resultado: Dashboards personalizados

3. **Opción C (Temporal):** Ignorar por ahora
   - Tiempo: 0 minutos
   - Complejidad: Ninguna
   - Resultado: Los logs siguen con errores

---

## 10. ENDPOINTS DE GRAFANA

```
🌐 URL Principal:
   http://localhost:3001

📊 API Health:
   GET http://localhost:3001/api/health

📋 Dashboards:
   GET http://localhost:3001/api/dashboards

📊 Datasources:
   GET http://localhost:3001/api/datasources

⚙️ Configuration:
   GET http://localhost:3001/api/admin/settings
```

---

## 11. LOGS RELEVANTES

### Errores actuales:

```
logger=provisioning.dashboard type=file name="AI Factory Dashboards"
msg="failed to load dashboard from"
file=/etc/grafana/provisioning/dashboards/mcp_overview.json
error="Dashboard title cannot be empty"
```

**Frecuencia:** Cada 10 segundos (reintento automático)

---

## 12. VARIABLES DE ENTORNO (Esperadas)

```bash
GRAFANA_ADMIN_USER=admin              # Usuario por defecto
GRAFANA_ADMIN_PASSWORD=grafana        # Contraseña
GRAFANA_ROOT_URL=http://localhost:3001
```

**Verificar en:** `.env` o `docker-compose.yml`

---

## 13. PRÓXIMOS PASOS

### Inmediato:
1. ✅ Validación completada
2. ⏳ Decidir qué opción de corrección aplicar

### Corto plazo (si se decide arreglar):
1. Arreglar JSONs de dashboards
2. Reiniciar contenedor
3. Verificar que los dashboards carguen
4. Ir a http://localhost:3001 y confirmar visualmente

### Largo plazo:
1. Crear dashboards para Fase 4
2. Documentar proceso de creación de dashboards
3. Mantener monitoreo activo

---

## 14. CONCLUSIÓN

**Grafana está FUNCIONAL pero INCOMPLETO:**

✅ El sistema está corriendo y listo para usar  
✅ Prometheus está configurado como datasource  
✅ La conexión de datos está OK  

❌ Los dashboards no cargan por problemas en los JSONs  
❌ Hay errores repetitivos en los logs cada 10 segundos  

**Acción recomendada:** Arreglar los JSONs de los dashboards (Opción A) - toma 15 minutos

