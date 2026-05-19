# 🚀 Guía de Despliegue - AI Factory

## ✅ Estado Actual
Los servicios básicos ya están corriendo:
- ✅ PostgreSQL (puerto 5432)
- ✅ Qdrant (puerto 6333)
- ✅ Redis (puerto 6379)
- ✅ MinIO (puerto 9000-9001)

---

## 📋 Paso a Paso para Desplegar

### **PASO 1: Verificar Servicios Básicos**

Abre PowerShell y ejecuta:

```powershell
cd "I:\Mi unidad\AIFact_Repo\ai-factory"
docker compose ps
```

**Debes ver 4 contenedores en estado "Up" y "healthy":**
- ia-factory-postgres
- ia-factory-qdrant
- ia-factory-redis
- ia-factory-minio

---

### **PASO 2: Construir las Imágenes de los Servicios**

Ejecuta este comando para construir todas las imágenes:

```powershell
docker compose build
```

**⏱️ Tiempo estimado:** 10-20 minutos (depende de tu conexión a internet)

**⚠️ Nota:** Si hay errores de conexión, espera unos minutos y vuelve a intentar.

---

### **PASO 3: Levantar Todos los Servicios**

Una vez que las imágenes estén construidas, levanta todos los servicios:

```powershell
docker compose up -d
```

**Esto levantará:**
- REST API (puerto 8000)
- Orchestrator (puerto 8100)
- MCP Hub (puerto 8001)
- Architect Agent (puerto 8200)
- Owner Agent (puerto 8201)
- Developer Agent (puerto 8202)
- LLM Gateway (puerto 8082)
- Frontend (puerto 3000)
- Y otros servicios auxiliares

---

### **PASO 4: Verificar que Todo Está Corriendo**

Espera 1-2 minutos y luego verifica:

```powershell
docker compose ps
```

**Debes ver aproximadamente 17 contenedores corriendo.**

Si algunos están en estado "starting" o "unhealthy", espera un poco más y vuelve a verificar.

---

### **PASO 5: Ver los Logs (Opcional pero Recomendado)**

Para ver qué está pasando, abre otra ventana de PowerShell y ejecuta:

```powershell
cd "I:\Mi unidad\AIFact_Repo\ai-factory"
docker compose logs -f
```

Esto te mostrará los logs en tiempo real. Presiona `Ctrl+C` para salir.

---

### **PASO 6: Probar los Servicios**

Abre tu navegador y prueba estos endpoints:

1. **Frontend:**
   ```
   http://localhost:3000
   ```

2. **REST API Health:**
   ```
   http://localhost:8000/healthz
   ```

3. **Orchestrator Health:**
   ```
   http://localhost:8100/healthz
   ```

4. **LLM Gateway Health:**
   ```
   http://localhost:8082/health
   ```

---

## 🔧 Comandos Útiles

### Ver estado de todos los servicios:
```powershell
docker compose ps
```

### Ver logs de un servicio específico:
```powershell
docker compose logs -f rest-api
docker compose logs -f orchestrator
docker compose logs -f developer-agent
```

### Reiniciar un servicio:
```powershell
docker compose restart rest-api
```

### Detener todos los servicios:
```powershell
docker compose down
```

### Detener y eliminar volúmenes (⚠️ borra datos):
```powershell
docker compose down -v
```

### Ver uso de recursos:
```powershell
docker stats
```

---

## ⚠️ Solución de Problemas

### Si un servicio no inicia:

1. **Ver los logs del servicio:**
   ```powershell
   docker compose logs nombre-del-servicio
   ```

2. **Reiniciar el servicio:**
   ```powershell
   docker compose restart nombre-del-servicio
   ```

3. **Reconstruir el servicio:**
   ```powershell
   docker compose up -d --build nombre-del-servicio
   ```

### Si hay errores de conexión al construir:

- Verifica tu conexión a internet
- Espera unos minutos y vuelve a intentar
- Algunos paquetes pueden tardar en descargarse

### Si un servicio está "unhealthy":

- Espera 1-2 minutos (los health checks pueden tardar)
- Verifica los logs: `docker compose logs nombre-del-servicio`
- Revisa que los servicios dependientes estén corriendo

---

## 📊 Puertos Importantes

| Servicio | Puerto | URL |
|----------|--------|-----|
| Frontend | 3000 | http://localhost:3000 |
| REST API | 8000 | http://localhost:8000 |
| MCP Hub | 8001 | http://localhost:8001 |
| LLM Gateway | 8082 | http://localhost:8082 |
| Orchestrator | 8100 | http://localhost:8100 |
| Architect Agent | 8200 | http://localhost:8200 |
| Owner Agent | 8201 | http://localhost:8201 |
| Developer Agent | 8202 | http://localhost:8202 |
| PostgreSQL | 5432 | localhost:5432 |
| Qdrant | 6333 | http://localhost:6333 |
| Redis | 6379 | localhost:6379 |
| MinIO | 9000 | http://localhost:9000 |
| MinIO Console | 9001 | http://localhost:9001 |

---

## ✅ Checklist de Despliegue

- [ ] Servicios básicos corriendo (postgres, qdrant, redis, minio)
- [ ] Imágenes construidas (`docker compose build`)
- [ ] Todos los servicios levantados (`docker compose up -d`)
- [ ] Frontend accesible en http://localhost:3000
- [ ] REST API responde en http://localhost:8000/healthz
- [ ] Orchestrator responde en http://localhost:8100/healthz

---

## 🎉 ¡Listo!

Una vez que todos los servicios estén corriendo, puedes:

1. Abrir el frontend en http://localhost:3000
2. Crear proyectos y sesiones
3. Usar los agentes de IA

**¡Disfruta de AI Factory!** 🚀

