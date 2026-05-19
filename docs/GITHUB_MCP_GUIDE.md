# 📘 Guía Completa: GitHub MCP - Crear Proyecto desde Cero

**Fecha**: 2025-10-10  
**Versión**: 1.0  
**Estado**: ✅ Production Ready

---

## 📋 Índice

1. [Resumen Ejecutivo](#resumen-ejecutivo)
2. [Arquitectura del Sistema](#arquitectura-del-sistema)
3. [Herramientas Disponibles](#herramientas-disponibles)
4. [Flujo de Trabajo: Proyecto desde Cero](#flujo-de-trabajo-proyecto-desde-cero)
5. [Ejemplos Prácticos](#ejemplos-prácticos)
6. [Referencia Completa de Herramientas](#referencia-completa-de-herramientas)
7. [Casos de Uso Comunes](#casos-de-uso-comunes)
8. [Troubleshooting](#troubleshooting)

---

## 🎯 Resumen Ejecutivo

Tu instancia de IA-Factory tiene integrado el **GitHub MCP Server oficial** a través de una arquitectura híbrida que expone **49 herramientas** para gestionar repositorios, archivos, commits, issues, pull requests y más.

### ✅ Lo que puedes hacer

- ✅ **Crear repositorios** (públicos/privados, con README, .gitignore, licencia)
- ✅ **Subir archivos** (uno a uno o múltiples en batch)
- ✅ **Crear branches** y gestionar el flujo Git
- ✅ **Hacer commits** (con mensajes personalizados)
- ✅ **Crear Pull Requests** y mergear cambios
- ✅ **Gestionar Issues** (crear, actualizar, comentar, sub-issues)
- ✅ **Buscar código** en repositorios
- ✅ **Listar releases y tags**
- ✅ **Fork de repositorios**
- ✅ **Y mucho más...**

### 🔐 Configuración Actual

```yaml
Status: ✅ ACTIVO
MCP Hub: http://localhost:8001
MCP Proxy: http://localhost:8002
Herramientas GitHub: 49
Herramientas Totales: 70 (21 Atlassian + 49 GitHub)
Modo: Read-Write (puedes crear/modificar/eliminar)
```

---

## 🏗️ Arquitectura del Sistema

```
┌──────────────────────────────────────────────────────────────┐
│  Cliente (REST API / curl / código Python)                   │
└───────────────────────────┬──────────────────────────────────┘
                            │ HTTP
┌───────────────────────────▼──────────────────────────────────┐
│  MCP Hub (Puerto 8001)                                        │
│  - Unifica múltiples plugins                                  │
│  - Atlassian Plugin (21 tools)                               │
│  - GitHub Plugin (49 tools vía proxy)                        │
└───────────────────────────┬──────────────────────────────────┘
                            │ HTTP
┌───────────────────────────▼──────────────────────────────────┐
│  MCP Proxy (Puerto 8002)                                      │
│  - Bridge HTTP ↔ stdio                                        │
│  - Gestiona lifecycle del GitHub MCP Server                  │
└───────────────────────────┬──────────────────────────────────┘
                            │ stdio (JSON-RPC)
┌───────────────────────────▼──────────────────────────────────┐
│  GitHub MCP Server (Go binary oficial)                        │
│  - 49 herramientas nativas de GitHub                         │
│  - Comunicación via stdio (stdin/stdout)                     │
└───────────────────────────┬──────────────────────────────────┘
                            │ HTTPS
┌───────────────────────────▼──────────────────────────────────┐
│  GitHub REST API (api.github.com)                            │
└──────────────────────────────────────────────────────────────┘
```

---

## 📦 Herramientas Disponibles

### Resumen por Categoría

| Categoría | Herramientas | Descripción |
|-----------|--------------|-------------|
| **Repositorios** | 7 | Crear, fork, buscar, listar |
| **Archivos** | 4 | Crear, actualizar, eliminar, leer |
| **Branches & Commits** | 5 | Crear branches, commits, listar, push |
| **Issues** | 10 | Crear, actualizar, comentar, sub-issues |
| **Pull Requests** | 12 | Crear, actualizar, review, merge |
| **Búsqueda** | 5 | Código, issues, PRs, repos, usuarios |
| **Releases & Tags** | 5 | Listar, obtener por tag |
| **Usuario** | 1 | Obtener perfil autenticado |

**Total: 49 herramientas**

### Lista Completa Alfabética

```
1.  add_comment_to_pending_review
2.  add_issue_comment
3.  add_sub_issue
4.  assign_copilot_to_issue
5.  create_and_submit_pull_request_review
6.  create_branch
7.  create_issue
8.  create_or_update_file
9.  create_pending_pull_request_review
10. create_pull_request
11. create_repository
12. delete_file
13. delete_pending_pull_request_review
14. fork_repository
15. get_commit
16. get_file_contents
17. get_issue
18. get_issue_comments
19. get_label
20. get_latest_release
21. get_me
22. get_release_by_tag
23. get_tag
24. get_team_members
25. get_teams
26. list_branches
27. list_commits
28. list_issue_types
29. list_issues
30. list_label
31. list_pull_requests
32. list_releases
33. list_sub_issues
34. list_tags
35. merge_pull_request
36. pull_request_read
37. push_files
38. remove_sub_issue
39. reprioritize_sub_issue
40. request_copilot_review
41. search_code
42. search_issues
43. search_pull_requests
44. search_repositories
45. search_users
46. submit_pending_pull_request_review
47. update_issue
48. update_pull_request
49. update_pull_request_branch
```

---

## 🚀 Flujo de Trabajo: Proyecto desde Cero

### 📌 Escenario: Crear un proyecto de desarrollo de software completo

Vamos a crear un proyecto **Node.js** con estructura inicial, documentación, y gestión de issues.

### Paso 1: Crear el Repositorio

**Herramienta**: `create_repository`

**Request**:
```bash
curl -X POST http://localhost:8001/mcp/tools/call \
  -H "Content-Type: application/json" \
  -d '{
    "name": "create_repository",
    "arguments": {
      "name": "mi-proyecto-nodejs",
      "description": "Proyecto de ejemplo: API REST con Node.js y Express",
      "private": false,
      "auto_init": true,
      "gitignore_template": "Node",
      "license_template": "mit"
    }
  }'
```

**Resultado**:
- ✅ Repo creado: `https://github.com/tu-usuario/mi-proyecto-nodejs`
- ✅ Con README.md inicial
- ✅ Con .gitignore para Node.js
- ✅ Con licencia MIT

---

### Paso 2: Crear la Estructura Inicial del Proyecto

Vamos a subir múltiples archivos. Usaremos `push_files` para hacerlo en batch.

**Herramienta**: `push_files`

**Request**:
```bash
curl -X POST http://localhost:8001/mcp/tools/call \
  -H "Content-Type: application/json" \
  -d '{
    "name": "push_files",
    "arguments": {
      "owner": "tu-usuario",
      "repo": "mi-proyecto-nodejs",
      "branch": "main",
      "files": [
        {
          "path": "package.json",
          "content": "{\n  \"name\": \"mi-proyecto-nodejs\",\n  \"version\": \"1.0.0\",\n  \"description\": \"API REST con Express\",\n  \"main\": \"src/index.js\",\n  \"scripts\": {\n    \"start\": \"node src/index.js\",\n    \"dev\": \"nodemon src/index.js\"\n  },\n  \"dependencies\": {\n    \"express\": \"^4.18.2\"\n  },\n  \"devDependencies\": {\n    \"nodemon\": \"^3.0.1\"\n  }\n}"
        },
        {
          "path": "src/index.js",
          "content": "const express = require('\''express'\'');\nconst app = express();\nconst PORT = process.env.PORT || 3000;\n\napp.use(express.json());\n\napp.get('\'/'\'', (req, res) => {\n  res.json({ message: '\''API funcionando correctamente'\'' });\n});\n\napp.listen(PORT, () => {\n  console.log(`Servidor corriendo en puerto ${PORT}`);\n});"
        },
        {
          "path": "src/routes/users.js",
          "content": "const express = require('\''express'\'');\nconst router = express.Router();\n\n// GET /api/users\nrouter.get('\'/'\'', (req, res) => {\n  res.json([{ id: 1, name: '\''Usuario Demo'\'' }]);\n});\n\nmodule.exports = router;"
        },
        {
          "path": ".env.example",
          "content": "PORT=3000\nNODE_ENV=development\nDATABASE_URL=postgresql://localhost:5432/mydb"
        }
      ],
      "message": "feat: estructura inicial del proyecto\n\n- Configuración de package.json\n- Servidor Express básico\n- Rutas de usuarios\n- Variables de entorno ejemplo"
    }
  }'
```

**Resultado**:
- ✅ Commit con mensaje descriptivo
- ✅ 4 archivos creados en una sola operación
- ✅ Estructura de carpetas `src/` creada automáticamente

---

### Paso 3: Crear Branch de Desarrollo

**Herramienta**: `create_branch`

**Request**:
```bash
curl -X POST http://localhost:8001/mcp/tools/call \
  -H "Content-Type: application/json" \
  -d '{
    "name": "create_branch",
    "arguments": {
      "owner": "tu-usuario",
      "repo": "mi-proyecto-nodejs",
      "branch": "develop",
      "from_branch": "main"
    }
  }'
```

---

### Paso 4: Agregar Documentación

**Herramienta**: `create_or_update_file`

**Request**:
```bash
curl -X POST http://localhost:8001/mcp/tools/call \
  -H "Content-Type: application/json" \
  -d '{
    "name": "create_or_update_file",
    "arguments": {
      "owner": "tu-usuario",
      "repo": "mi-proyecto-nodejs",
      "path": "README.md",
      "content": "# Mi Proyecto Node.js\n\n## 🚀 Inicio Rápido\n\n```bash\n# Instalar dependencias\nnpm install\n\n# Iniciar en modo desarrollo\nnpm run dev\n\n# Iniciar en producción\nnpm start\n```\n\n## 📁 Estructura\n\n```\nmi-proyecto-nodejs/\n├── src/\n│   ├── index.js       # Punto de entrada\n│   └── routes/        # Rutas de la API\n├── package.json\n└── .env.example\n```\n\n## 🛠️ Tecnologías\n\n- Node.js\n- Express.js\n- PostgreSQL\n\n## 📝 Licencia\n\nMIT",
      "message": "docs: actualizar README con documentación completa",
      "branch": "develop"
    }
  }'
```

---

### Paso 5: Crear Issues para el Backlog

**Herramienta**: `create_issue`

**Request (Issue 1)**:
```bash
curl -X POST http://localhost:8001/mcp/tools/call \
  -H "Content-Type: application/json" \
  -d '{
    "name": "create_issue",
    "arguments": {
      "owner": "tu-usuario",
      "repo": "mi-proyecto-nodejs",
      "title": "Implementar autenticación JWT",
      "body": "## Descripción\n\nImplementar sistema de autenticación con JSON Web Tokens.\n\n## Tareas\n\n- [ ] Instalar dependencias (jsonwebtoken, bcrypt)\n- [ ] Crear modelo de Usuario\n- [ ] Implementar registro\n- [ ] Implementar login\n- [ ] Middleware de autenticación\n- [ ] Proteger rutas\n\n## Criterios de Aceptación\n\n- Usuario puede registrarse\n- Usuario puede hacer login y recibir token\n- Rutas protegidas validan el token",
      "labels": ["enhancement", "backend"]
    }
  }'
```

**Request (Issue 2)**:
```bash
curl -X POST http://localhost:8001/mcp/tools/call \
  -H "Content-Type: application/json" \
  -d '{
    "name": "create_issue",
    "arguments": {
      "owner": "tu-usuario",
      "repo": "mi-proyecto-nodejs",
      "title": "Configurar base de datos PostgreSQL",
      "body": "## Descripción\n\nConfigurar conexión a PostgreSQL con Sequelize.\n\n## Tareas\n\n- [ ] Instalar Sequelize y pg\n- [ ] Configurar conexión\n- [ ] Crear modelos\n- [ ] Migraciones\n- [ ] Seeds iniciales",
      "labels": ["backend", "database"]
    }
  }'
```

---

### Paso 6: Crear Pull Request

Después de trabajar en la branch `develop`, crear PR para merger a `main`.

**Herramienta**: `create_pull_request`

**Request**:
```bash
curl -X POST http://localhost:8001/mcp/tools/call \
  -H "Content-Type: application/json" \
  -d '{
    "name": "create_pull_request",
    "arguments": {
      "owner": "tu-usuario",
      "repo": "mi-proyecto-nodejs",
      "title": "Release v1.0.0 - Estructura inicial",
      "body": "## Cambios\n\n- ✅ Estructura de proyecto configurada\n- ✅ Servidor Express básico\n- ✅ Documentación actualizada\n- ✅ Rutas de usuarios\n\n## Testing\n\n- [x] Servidor inicia correctamente\n- [x] Endpoint raíz responde\n- [x] package.json válido\n\n## Issues Relacionados\n\nN/A (setup inicial)",
      "head": "develop",
      "base": "main"
    }
  }'
```

---

### Paso 7: Mergear Pull Request

**Herramienta**: `merge_pull_request`

**Request**:
```bash
curl -X POST http://localhost:8001/mcp/tools/call \
  -H "Content-Type: application/json" \
  -d '{
    "name": "merge_pull_request",
    "arguments": {
      "owner": "tu-usuario",
      "repo": "mi-proyecto-nodejs",
      "pull_number": 1,
      "merge_method": "squash",
      "commit_title": "Release v1.0.0",
      "commit_message": "Estructura inicial del proyecto completa"
    }
  }'
```

---

### Paso 8: Agregar Archivos Adicionales (Commit Incremental)

**Herramienta**: `create_or_update_file`

**Request (Agregar tests)**:
```bash
curl -X POST http://localhost:8001/mcp/tools/call \
  -H "Content-Type: application/json" \
  -d '{
    "name": "create_or_update_file",
    "arguments": {
      "owner": "tu-usuario",
      "repo": "mi-proyecto-nodejs",
      "path": "tests/server.test.js",
      "content": "const request = require('\''supertest'\'');\nconst app = require('\''../src/index'\'');\n\ndescribe('\''GET /'\'', () => {\n  it('\''should return API status'\'', async () => {\n    const res = await request(app).get('\'/'\'');\n    expect(res.statusCode).toBe(200);\n    expect(res.body.message).toBe('\''API funcionando correctamente'\'');\n  });\n});",
      "message": "test: agregar tests para endpoint raíz",
      "branch": "main"
    }
  }'
```

---

## 💡 Ejemplos Prácticos

### Ejemplo 1: Actualizar archivo existente

```bash
# Paso 1: Obtener el archivo actual (necesitas el SHA)
curl -X POST http://localhost:8001/mcp/tools/call \
  -H "Content-Type: application/json" \
  -d '{
    "name": "get_file_contents",
    "arguments": {
      "owner": "tu-usuario",
      "repo": "mi-proyecto-nodejs",
      "path": "package.json",
      "branch": "main"
    }
  }'

# Paso 2: Actualizar con el SHA
curl -X POST http://localhost:8001/mcp/tools/call \
  -H "Content-Type: application/json" \
  -d '{
    "name": "create_or_update_file",
    "arguments": {
      "owner": "tu-usuario",
      "repo": "mi-proyecto-nodejs",
      "path": "package.json",
      "content": "{...nuevo contenido...}",
      "message": "chore: actualizar dependencias",
      "sha": "abc123def456...",
      "branch": "main"
    }
  }'
```

---

### Ejemplo 2: Buscar código en el repositorio

```bash
curl -X POST http://localhost:8001/mcp/tools/call \
  -H "Content-Type: application/json" \
  -d '{
    "name": "search_code",
    "arguments": {
      "query": "express repo:tu-usuario/mi-proyecto-nodejs",
      "max_results": 10
    }
  }'
```

---

### Ejemplo 3: Listar commits recientes

```bash
curl -X POST http://localhost:8001/mcp/tools/call \
  -H "Content-Type: application/json" \
  -d '{
    "name": "list_commits",
    "arguments": {
      "owner": "tu-usuario",
      "repo": "mi-proyecto-nodejs",
      "sha": "main",
      "per_page": 10
    }
  }'
```

---

### Ejemplo 4: Crear sub-issues

```bash
# Paso 1: Crear issue padre
curl -X POST http://localhost:8001/mcp/tools/call \
  -H "Content-Type: application/json" \
  -d '{
    "name": "create_issue",
    "arguments": {
      "owner": "tu-usuario",
      "repo": "mi-proyecto-nodejs",
      "title": "Epic: Sistema de autenticación completo",
      "body": "Epic para agrupar todas las tareas de autenticación"
    }
  }'

# Paso 2: Agregar sub-issue
curl -X POST http://localhost:8001/mcp/tools/call \
  -H "Content-Type: application/json" \
  -d '{
    "name": "add_sub_issue",
    "arguments": {
      "owner": "tu-usuario",
      "repo": "mi-proyecto-nodejs",
      "issue_number": 1,
      "sub_issue_number": 2
    }
  }'
```

---

## 📖 Referencia Completa de Herramientas

### 🗂️ Categoría: Repositorios

| Herramienta | Descripción | Parámetros Clave |
|-------------|-------------|------------------|
| `create_repository` | Crear nuevo repositorio | `name`, `description`, `private`, `auto_init`, `gitignore_template`, `license_template` |
| `fork_repository` | Fork de repositorio existente | `owner`, `repo`, `organization` (opcional) |
| `search_repositories` | Buscar repositorios en GitHub | `query`, `max_results` |

### 📄 Categoría: Archivos

| Herramienta | Descripción | Parámetros Clave |
|-------------|-------------|------------------|
| `create_or_update_file` | Crear o actualizar archivo | `owner`, `repo`, `path`, `content`, `message`, `branch`, `sha` (para actualizar) |
| `delete_file` | Eliminar archivo | `owner`, `repo`, `path`, `message`, `sha`, `branch` |
| `get_file_contents` | Leer contenido de archivo | `owner`, `repo`, `path`, `branch` |
| `push_files` | Subir múltiples archivos (batch) | `owner`, `repo`, `branch`, `files[]`, `message` |

### 🌿 Categoría: Branches & Commits

| Herramienta | Descripción | Parámetros Clave |
|-------------|-------------|------------------|
| `create_branch` | Crear nueva branch | `owner`, `repo`, `branch`, `from_branch` |
| `list_branches` | Listar branches | `owner`, `repo` |
| `list_commits` | Listar commits | `owner`, `repo`, `sha`, `per_page` |
| `get_commit` | Obtener detalles de un commit | `owner`, `repo`, `ref` |

### 🐛 Categoría: Issues

| Herramienta | Descripción | Parámetros Clave |
|-------------|-------------|------------------|
| `create_issue` | Crear issue | `owner`, `repo`, `title`, `body`, `labels`, `assignees` |
| `update_issue` | Actualizar issue | `owner`, `repo`, `issue_number`, `title`, `body`, `state` |
| `get_issue` | Obtener detalles de issue | `owner`, `repo`, `issue_number` |
| `list_issues` | Listar issues | `owner`, `repo`, `state`, `labels`, `per_page` |
| `add_issue_comment` | Agregar comentario | `owner`, `repo`, `issue_number`, `body` |
| `add_sub_issue` | Agregar sub-issue | `owner`, `repo`, `issue_number`, `sub_issue_number` |
| `list_sub_issues` | Listar sub-issues | `owner`, `repo`, `issue_number` |
| `remove_sub_issue` | Remover sub-issue | `owner`, `repo`, `issue_number`, `sub_issue_number` |
| `search_issues` | Buscar issues | `query`, `max_results` |

### 🔀 Categoría: Pull Requests

| Herramienta | Descripción | Parámetros Clave |
|-------------|-------------|------------------|
| `create_pull_request` | Crear PR | `owner`, `repo`, `title`, `body`, `head`, `base` |
| `update_pull_request` | Actualizar PR | `owner`, `repo`, `pull_number`, `title`, `body`, `state` |
| `merge_pull_request` | Mergear PR | `owner`, `repo`, `pull_number`, `merge_method`, `commit_title` |
| `list_pull_requests` | Listar PRs | `owner`, `repo`, `state`, `per_page` |
| `pull_request_read` | Leer detalles de PR | `owner`, `repo`, `pull_number` |
| `create_pending_pull_request_review` | Crear review pendiente | `owner`, `repo`, `pull_number` |
| `add_comment_to_pending_review` | Agregar comentario a review | `owner`, `repo`, `pull_number`, `body` |
| `submit_pending_pull_request_review` | Enviar review | `owner`, `repo`, `pull_number`, `event` |
| `update_pull_request_branch` | Actualizar branch del PR | `owner`, `repo`, `pull_number` |

### 🔍 Categoría: Búsqueda

| Herramienta | Descripción | Parámetros Clave |
|-------------|-------------|------------------|
| `search_code` | Buscar código | `query`, `max_results` |
| `search_issues` | Buscar issues | `query`, `max_results` |
| `search_pull_requests` | Buscar PRs | `query`, `max_results` |
| `search_repositories` | Buscar repositorios | `query`, `max_results` |
| `search_users` | Buscar usuarios | `query`, `max_results` |

### 🏷️ Categoría: Releases & Tags

| Herramienta | Descripción | Parámetros Clave |
|-------------|-------------|------------------|
| `list_releases` | Listar releases | `owner`, `repo` |
| `get_latest_release` | Obtener última release | `owner`, `repo` |
| `get_release_by_tag` | Obtener release por tag | `owner`, `repo`, `tag` |
| `list_tags` | Listar tags | `owner`, `repo` |
| `get_tag` | Obtener detalles de tag | `owner`, `repo`, `tag` |

### 👤 Categoría: Usuario

| Herramienta | Descripción | Parámetros Clave |
|-------------|-------------|------------------|
| `get_me` | Obtener perfil del usuario autenticado | N/A |

---

## 🎯 Casos de Uso Comunes

### Caso 1: Migrar proyecto local a GitHub

```bash
# 1. Crear repositorio
create_repository(name="mi-proyecto", private=false)

# 2. Subir todos los archivos
push_files(
  files=[...lista de archivos locales...],
  message="Initial commit"
)

# 3. Crear branches
create_branch(branch="develop", from_branch="main")
create_branch(branch="staging", from_branch="develop")
```

---

### Caso 2: Automatizar release

```bash
# 1. Mergear PRs a main
merge_pull_request(pull_number=5, merge_method="squash")

# 2. Crear tag
# (Usar GitHub API directamente o via push_files con tag)

# 3. Actualizar CHANGELOG
create_or_update_file(
  path="CHANGELOG.md",
  content="...",
  message="docs: actualizar CHANGELOG para v1.2.0"
)
```

---

### Caso 3: Gestión de issues

```bash
# 1. Crear epic
create_issue(title="Epic: Feature X", body="...")

# 2. Crear sub-issues
create_issue(title="Tarea 1: Backend")
add_sub_issue(issue_number=1, sub_issue_number=2)

create_issue(title="Tarea 2: Frontend")
add_sub_issue(issue_number=1, sub_issue_number=3)

# 3. Actualizar progreso
update_issue(issue_number=2, state="closed")
add_issue_comment(issue_number=1, body="Backend completado ✅")
```

---

## 🔧 Troubleshooting

### ❌ Error: "Bad credentials"

**Causa**: Token de GitHub inválido o expirado

**Solución**:
```bash
# Verificar token en .env
cd /home/apiux-dev-ia/apps/ai-factory
grep GITHUB_TOKEN .env

# Regenerar token si es necesario
# https://github.com/settings/tokens
# Scopes requeridos: repo, read:org, read:user

# Actualizar .env y reiniciar
docker compose restart mcp-proxy mcp-hub
```

---

### ❌ Error: "Resource not accessible by integration"

**Causa**: Token sin permisos suficientes

**Solución**:
- Verificar que el token tenga scope `repo` completo
- Para organizaciones, verificar permisos del token en la org

---

### ❌ Error: "Reference already exists"

**Causa**: Intentando crear branch que ya existe

**Solución**:
```bash
# Listar branches existentes
curl -X POST http://localhost:8001/mcp/tools/call \
  -H "Content-Type: application/json" \
  -d '{
    "name": "list_branches",
    "arguments": {
      "owner": "tu-usuario",
      "repo": "mi-proyecto"
    }
  }'

# Usar nombre diferente o eliminar branch existente
```

---

### ❌ Error: "sha is required"

**Causa**: Intentando actualizar archivo sin proporcionar SHA

**Solución**:
```bash
# Primero obtener el SHA del archivo
curl -X POST http://localhost:8001/mcp/tools/call \
  -H "Content-Type: application/json" \
  -d '{
    "name": "get_file_contents",
    "arguments": {
      "owner": "tu-usuario",
      "repo": "mi-proyecto",
      "path": "archivo.txt"
    }
  }'

# Usar el SHA retornado en el update
```

---

## 📚 Recursos Adicionales

### Documentación Relacionada

- [GITHUB_TOKEN_SETUP.md](../services/core/api-layer/mcp-server/GITHUB_TOKEN_SETUP.md) - Guía para crear token
- [GITHUB_ENV_VARS.md](../services/core/api-layer/mcp-server/GITHUB_ENV_VARS.md) - Variables de ambiente
- [GITHUB_INTEGRATION_COMPLETE.md](../services/core/api-layer/mcp-server/GITHUB_INTEGRATION_COMPLETE.md) - Detalles de implementación

### APIs de Prueba

```bash
# Health check
curl http://localhost:8001/health | jq

# Listar todas las herramientas
curl http://localhost:8001/mcp/tools | jq

# Listar solo herramientas de GitHub (desde proxy)
curl http://localhost:8002/mcp/tools | jq
```

### Logs útiles

```bash
# Ver logs del MCP Hub
docker logs -f ia-factory-mcp-hub

# Ver logs del MCP Proxy
docker logs -f ia-factory-mcp-proxy

# Ver logs del GitHub MCP Server (dentro del proxy)
docker logs ia-factory-mcp-proxy 2>&1 | grep "github-mcp-server"
```

---

## 🎓 Mejores Prácticas

### ✅ DO (Hacer)

- ✅ Usar `push_files` para múltiples archivos (más eficiente)
- ✅ Siempre incluir mensajes de commit descriptivos
- ✅ Crear branches para features (`feature/nombre`)
- ✅ Usar PRs para mergear a main
- ✅ Etiquetar issues con labels apropiadas
- ✅ Incluir descripción detallada en PRs

### ❌ DON'T (Evitar)

- ❌ No hacer commits directos a main (usar PRs)
- ❌ No usar mensajes de commit vagos ("fix", "update")
- ❌ No olvidar el SHA al actualizar archivos
- ❌ No exponer secrets en el código (usar .env)
- ❌ No crear issues sin descripción clara

---

## 🚀 Conclusión

Con estas **49 herramientas de GitHub MCP**, puedes automatizar completamente el ciclo de vida de desarrollo de software:

✅ **Crear proyectos** desde cero  
✅ **Subir código** con commits estructurados  
✅ **Gestionar branches** y flujo Git  
✅ **Crear y revisar PRs**  
✅ **Administrar issues** y backlog  
✅ **Buscar código** en repositorios  
✅ **Y mucho más...**

Todo desde una **API REST unificada** en `http://localhost:8001`.

---

**¿Preguntas o necesitas más ejemplos?**

- Consulta los logs: `docker logs ia-factory-mcp-hub`
- Verifica health: `curl http://localhost:8001/health | jq`
- Revisa documentación: `/docs/GITHUB_*.md`

¡Happy coding! 🎉

