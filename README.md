# 🏭 IA Factory - Sistema de Orquestación de Agentes IA

Sistema completo de microservicios para orquestar múltiples agentes de IA (Architect, Owner, Developer) con integración de LLM Gateway, servicios de vectorización y almacenamiento.

---

## 🐛 **Debugging & Testing** ⚡ NUEVO

El sistema incluye **configuración completa de debugging remoto** con debugpy:

### 📚 Guías Disponibles

| Documento | Para qué sirve | Cuándo usar |
|-----------|----------------|-------------|
| **[RESUMEN_DEBUG.md](./RESUMEN_DEBUG.md)** | Resumen ejecutivo | Primero lee esto |
| **[QUICK_START_DEBUG.md](./QUICK_START_DEBUG.md)** | Inicio rápido (5 min) | Quiero empezar ya |
| **[DEBUG_GUIDE.md](./DEBUG_GUIDE.md)** | Guía completa | Referencia completa |
| **[README_DEBUG_SETUP.md](./README_DEBUG_SETUP.md)** | Detalles técnicos | Info técnica detallada |

### ⚡ Quick Start

```bash
# Ver resumen
cat RESUMEN_DEBUG.md

# Validar que todo funciona
./scripts/validate_debug_setup.sh

# Probar todos los servicios
./scripts/test_services.sh

# Abrir VS Code y empezar (Ctrl+Shift+D → F5)
code .
```

### 🔌 Puertos de Debug

| Servicio | HTTP | Debug |
|----------|------|-------|
| REST API | 8000 | **5684** |
| Orchestrator | 8100 | **5678** |
| Architect Agent | 8200 | **5682** |
| Owner Agent | 8201 | **5679** |
| Developer Agent | 8202 | **5683** |
| LLM Gateway | 8082 | **5680** |
| Vector Service | 8205 | **5685** |
| Storage | 8206 | **5681** |

Ver todos los puertos: [RESUMEN_DEBUG.md](./RESUMEN_DEBUG.md#-puertos-disponibles)

---

## 📦 Arquitectura

### Servicios Principales

#### 🔧 API Layer
- **REST API** (`:8000`) - API REST principal para frontend
- **MCP Hub** (`:8001`) - Servidor MCP para integraciones Atlassian (Jira, Confluence)

#### 🧠 Orchestration Layer  
- **Orchestrator** (`:8100`) - Coordinación central y routing de tareas

#### 🤖 Agent Layer
- **Architect Agent** (`:8200`) - Diseño y arquitectura
- **Owner Agent** (`:8201`) - Análisis de requisitos y RAG
- **Developer Agent** (`:8202`) - Implementación con Codex

#### 💾 Data Services
- **Vector Service** (`:8205`) - Búsqueda vectorial con Qdrant
- **Storage Service** (`:8206`) - Persistencia en PostgreSQL/MinIO
- **Embeddings Service** (`:8210`) - Generación de embeddings

#### 🌐 LLM Gateway
- **Gateway** (`:8082`) - Router y balanceador de LLMs
- **Groq Service** (`:8081`) - Proveedor Groq (Llama, Mixtral)
- **Gemini Service** (`:8003`) - Proveedor Google Gemini

#### 🖥️ Frontend
- **Next.js App** (`:3000`) - Interfaz de usuario

#### 🗄️ Infrastructure
- **PostgreSQL** (`:5432`) - Base de datos relacional
- **Qdrant** (`:6333`) - Base de datos vectorial
- **MinIO** (`:9000`, `:9001`) - Object storage
- **Redis** (`:6379`) - Caché para LLM Gateway

---

## 🚀 Inicio Rápido

### 1. Prerrequisitos

```bash
docker --version  # >= 20.10
docker compose version  # >= 2.0
```

### 2. Configuración

```bash
# Clonar el repositorio
git clone <repo-url>
cd ai-factory

# Configurar variables de entorno
cp .env.example .env
# Editar .env con tus API keys
```

### 3. Iniciar Servicios

```bash
# Construir e iniciar todos los servicios
docker compose up -d

# Ver logs
docker compose logs -f

# Verificar estado
docker ps
```

### 4. Verificar que Funciona

```bash
# Probar todos los servicios
./scripts/test_services.sh

# O probar individualmente
curl http://localhost:8000/healthz    # REST API
curl http://localhost:8100/healthz    # Orchestrator
curl http://localhost:8082/health     # LLM Gateway
curl http://localhost:3000             # Frontend
```

---

## 🧪 Testing

```bash
# Test completo de todos los servicios
./scripts/test_services.sh

# Test de puertos de debug
./scripts/test_debug_ports.sh

# Validar configuración de debug
./scripts/validate_debug_setup.sh

# Tests específicos
curl http://localhost:8082/models  # Listar modelos LLM disponibles
```

---

## 📖 Documentación

### Debugging & Development
- [RESUMEN_DEBUG.md](./RESUMEN_DEBUG.md) - Resumen ejecutivo
- [QUICK_START_DEBUG.md](./QUICK_START_DEBUG.md) - Inicio rápido debugging
- [DEBUG_GUIDE.md](./DEBUG_GUIDE.md) - Guía completa de debugging

### Scripts Útiles (`/scripts/`)
- `enable_debug.sh` - Activar modo debugging
- `disable_debug.sh` - Desactivar debugging
- `test_services.sh` - Probar todos los servicios
- `test_debug_ports.sh` - Verificar puertos de debug
- `validate_debug_setup.sh` - Validación completa

---

## 🔧 Configuración

### Variables de Entorno Principales

```bash
# LLM API Keys
OPENAI_API_KEY=sk-...
GROQ_API_KEY=gsk_...
GEMINI_API_KEY=AIza...

# Database
POSTGRES_PASSWORD=password

# MinIO
MINIO_ACCESS_KEY=minioadmin
MINIO_SECRET_KEY=minioadmin

# Debugging (opcional)
ENABLE_DEBUGPY=true  # Para desarrollo
LOG_LEVEL=DEBUG      # Para logs detallados
```

Ver archivo `.env` completo para todas las opciones.

---

## 🏗️ Desarrollo

### Estructura del Proyecto

```
ai-factory/
├── services/
│   ├── core/
│   │   ├── api-layer/
│   │   │   ├── rest-api/
│   │   │   └── mcp-server/
│   │   ├── orchestration/
│   │   │   └── orchestrator/
│   │   └── agent-layer/
│   │       ├── architect-agent/
│   │       ├── owner-agent/
│   │       └── developer-agent/
│   ├── data/
│   │   ├── vector-service/
│   │   ├── storage-service/
│   │   └── embeddings-service/
│   ├── external/
│   │   └── llm-gateway/
│   └── frontend/
├── scripts/
├── config/
└── docker-compose.yml
```

### Debugging con VS Code

```bash
# 1. Abrir proyecto
code .

# 2. Abrir Run and Debug (Ctrl+Shift+D)

# 3. Seleccionar configuración (ej: "🧠 Debug Orchestrator")

# 4. Poner breakpoint (F9) y presionar F5
```

Ver [QUICK_START_DEBUG.md](./QUICK_START_DEBUG.md) para más detalles.

---

## 📊 Estado del Sistema

### Verificar Contenedores

```bash
# Ver todos los contenedores
docker ps --format "table {{.Names}}\t{{.Status}}"

# Deberías ver 17 contenedores healthy
```

### Logs

```bash
# Ver logs de un servicio
docker logs -f ia-factory-orchestrator

# Ver logs de todos los servicios
docker compose logs -f

# Filtrar por nivel
docker logs ia-factory-orchestrator | grep ERROR
```

---

## 🐛 Troubleshooting

### Contenedor Unhealthy

```bash
# Ver logs del contenedor
docker logs ia-factory-<servicio>

# Ver estado del healthcheck
docker inspect ia-factory-<servicio> --format='{{json .State.Health}}'

# Recrear contenedor
docker compose up -d --force-recreate <servicio>
```

### Puerto Ocupado

```bash
# Ver qué proceso usa el puerto
sudo lsof -i :8000

# Detener todos los contenedores
docker compose down

# Reiniciar
docker compose up -d
```

### Base de Datos

```bash
# Conectar a PostgreSQL
docker exec -it ia-factory-postgres psql -U postgres -d ai_factory

# Ver bases de datos
\l

# Ver tablas
\dt
```

Ver más en [DEBUG_GUIDE.md](./DEBUG_GUIDE.md#troubleshooting)

---

## 🔒 Producción

### Checklist Pre-Producción

- [ ] Deshabilitar debugging: `./scripts/disable_debug.sh`
- [ ] Configurar variables de entorno de producción
- [ ] Cambiar contraseñas por defecto
- [ ] Habilitar HTTPS/TLS
- [ ] Configurar backups de bases de datos
- [ ] Revisar logs de seguridad

---

## 📄 Licencia

[Especificar licencia]

---

## 🤝 Contribuir

[Instrucciones para contribuir]

---

## 📞 Soporte

- **Issues**: [GitHub Issues](link-to-issues)
- **Documentación**: Ver carpeta `/docs`
- **Debug Guide**: [DEBUG_GUIDE.md](./DEBUG_GUIDE.md)

---

**¿Primera vez?** → Empieza con [QUICK_START_DEBUG.md](./QUICK_START_DEBUG.md)

**¿Problemas?** → Revisa [DEBUG_GUIDE.md](./DEBUG_GUIDE.md#troubleshooting)

**¿Debugging?** → Abre VS Code y presiona F5 🚀
