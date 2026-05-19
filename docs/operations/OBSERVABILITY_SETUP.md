# 📊 Guía de Observabilidad - AI Factory

## 📋 Resumen

El stack de observabilidad (Prometheus + Grafana) ha sido reorganizado en archivos separados para permitir optimizaciones por ambiente sin afectar datos históricos ni dashboards existentes.

## 🏗️ Estructura

```
docker-compose.yml                    # Servicios principales (sin observabilidad)
docker-compose.observability.yml      # Stack completo de observabilidad
docker-compose.observability.dev.yml # Optimizaciones para desarrollo
```

## 🚀 Uso por Ambiente

### Producción

**Comando:**
```bash
docker-compose -f docker-compose.yml -f docker-compose.observability.yml up -d
```

**Características:**
- ✅ Scrape interval: 15s (global), 30s (por job)
- ✅ Retención: 15 días
- ✅ Recursos completos: 1 CPU / 1GB RAM (Prometheus), 1 CPU / 512MB RAM (Grafana)
- ✅ Todos los exporters activos
- ✅ Configuración idéntica al estado actual

**Archivos de configuración:**
- `config/prometheus/prometheus.yml` (producción)

### Desarrollo

**Comando:**
```bash
docker-compose -f docker-compose.yml -f docker-compose.observability.yml -f docker-compose.observability.dev.yml up -d
```

**Optimizaciones:**
- 🔧 Scrape interval: 60s (global), 120s (por job) = **75% menos carga**
- 🔧 Retención: 7 días (vs 15 en prod) = **menos espacio en disco**
- 🔧 Recursos reducidos: 0.5 CPU / 512MB RAM (Prometheus), 0.5 CPU / 256MB RAM (Grafana)
- ✅ Mismos job_names, targets, labels = **100% compatible con dashboards**

**Archivos de configuración:**
- `config/prometheus/prometheus.dev.yml` (desarrollo)

### QA (Opcional)

Para QA, puedes usar la configuración de producción o crear una intermedia:

```bash
# Opción 1: Usar producción (recomendado)
docker-compose -f docker-compose.yml -f docker-compose.observability.yml up -d

# Opción 2: Crear docker-compose.observability.qa.yml con valores intermedios
# (scrape_interval: 30s global, 60s por job, retención: 10 días)
```

## 🔒 Garantías de Compatibilidad

### ✅ Métricas
- **NO se modifican** nombres de métricas
- **NO se modifican** job_names en Prometheus
- **NO se modifican** targets (servicios monitoreados)
- **NO se modifican** labels (component, layer, etc.)
- **NO se modifican** rutas `/metrics`

### ✅ Persistencia
- **Mismos volúmenes**: `prometheus-data`, `grafana-data`
- **Mismos paths internos**: `/prometheus`, `/var/lib/grafana`
- **Datos históricos preservados**: No se eliminan ni recrean volúmenes

### ✅ Dashboards
- **Mismos datasources**: Prometheus configurado igual
- **Dashboards intactos**: No se eliminan ni modifican
- **Queries compatibles**: Todas las queries existentes funcionan

## 📊 Comparación de Configuraciones

| Aspecto | Producción | Desarrollo |
|---------|-----------|------------|
| **Scrape Interval Global** | 15s | 60s (4x menos) |
| **Scrape Interval por Job** | 30s | 120s (4x menos) |
| **Retención** | 15 días | 7 días |
| **Prometheus CPU** | 1.0 | 0.5 |
| **Prometheus RAM** | 1GB | 512MB |
| **Grafana CPU** | 1.0 | 0.5 |
| **Grafana RAM** | 512MB | 256MB |
| **Reducción de Carga** | - | ~75% |

## 🔧 Comandos Útiles

### Verificar servicios de observabilidad
```bash
docker-compose -f docker-compose.yml -f docker-compose.observability.yml ps
```

### Ver logs de Prometheus
```bash
docker-compose -f docker-compose.yml -f docker-compose.observability.yml logs -f prometheus
```

### Ver logs de Grafana
```bash
docker-compose -f docker-compose.yml -f docker-compose.observability.yml logs -f grafana
```

### Recargar configuración de Prometheus (sin reiniciar)
```bash
curl -X POST http://localhost:9090/-/reload
```

### Verificar targets de Prometheus
```bash
curl http://localhost:9090/api/v1/targets | jq
```

### Acceder a servicios
- **Prometheus**: http://localhost:9090
- **Grafana**: http://localhost:3001
  - Usuario: `${GRAFANA_ADMIN_USER}` (desde .env)
  - Contraseña: `${GRAFANA_ADMIN_PASSWORD}` (desde .env)

## 🛠️ Troubleshooting

### Problema: Volúmenes no encontrados

Si Docker Compose no encuentra los volúmenes existentes:

1. **Verificar nombre del proyecto:**
   ```bash
   docker volume ls | grep prometheus
   docker volume ls | grep grafana
   ```

2. **Ajustar en docker-compose.observability.yml:**
   ```yaml
   volumes:
     prometheus-data:
       external: true
       name: <nombre-exacto-del-volumen>  # Ej: ai-factory_prometheus-data
   ```

### Problema: Prometheus no scrapea servicios

1. **Verificar que los servicios están corriendo:**
   ```bash
   docker-compose ps
   ```

2. **Verificar configuración:**
   ```bash
   docker exec ia-factory-prometheus cat /etc/prometheus/prometheus.yml
   ```

3. **Verificar targets en Prometheus UI:**
   - Ir a http://localhost:9090/targets
   - Verificar que todos los targets estén "UP"

### Problema: Grafana no muestra datos

1. **Verificar datasource:**
   - Ir a http://localhost:3001/datasources
   - Verificar que "Prometheus" esté configurado y funcional

2. **Verificar que Prometheus tiene datos:**
   ```bash
   curl http://localhost:9090/api/v1/query?query=up
   ```

## 📝 Notas Importantes

1. **Primera vez**: Si es la primera vez que usas los archivos de observabilidad, Docker Compose creará los volúmenes automáticamente.

2. **Migración**: Si ya tienes volúmenes existentes, Docker Compose los usará automáticamente si tienen el nombre correcto (prefijo del proyecto).

3. **Profiles**: Los servicios usan profiles (`observability`, `observability-full`, `observability-lite`, `observability-dev`) para facilitar el control por ambiente.

4. **Red**: Los servicios usan la red externa `ia-factory-network` que debe existir (se crea con docker-compose.yml principal).

## 🔄 Migración desde Configuración Anterior

Si vienes de la configuración anterior (servicios en docker-compose.yml principal):

1. **Los volúmenes se mantienen**: No se pierden datos
2. **Los dashboards se mantienen**: Grafana usa el mismo volumen
3. **Las métricas se mantienen**: Prometheus usa el mismo volumen
4. **Solo cambia la organización**: Los servicios ahora están en archivos separados

**No se requiere migración de datos** - todo es automático.

## 📚 Referencias

- [Prometheus Documentation](https://prometheus.io/docs/)
- [Grafana Documentation](https://grafana.com/docs/)
- [Docker Compose Profiles](https://docs.docker.com/compose/profiles/)

