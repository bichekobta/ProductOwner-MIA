# 🐙 GitHub Client - Shared Library

**Versión**: 1.0.0  
**Propósito**: Biblioteca compartida para integración con GitHub MCP en IA-Factory

---

## 📋 Resumen

Esta biblioteca proporciona funciones para interactuar con GitHub a través del MCP Hub, permitiendo:

- ✅ **Push de código** generado a repositorios de GitHub
- ✅ **Creación de branches** automática
- ✅ **Creación de Pull Requests**
- ✅ **Manejo robusto de errores**
- ✅ **Logging detallado**

---

## 🚀 Instalación

```bash
cd services/shared/github-client
pip install -e .
```

---

## 📖 Uso

### Push de Código

```python
from github_client import push_code_to_github, GitHubIntegrationError

try:
    result = await push_code_to_github(
        mcp_hub_url="http://mcp-hub:8001",
        owner="mi-usuario",
        repo="mi-proyecto",
        branch_name="feature/new-feature",
        commit_message="feat: implement new feature",
        files_to_commit=[
            {"path": "src/main.py", "content": "print('Hello World')"},
            {"path": "tests/test_main.py", "content": "def test_main(): ..."},
        ],
        base_branch="main",
        session_id="session-123",
    )
    
    if result["success"]:
        print(f"✅ Code pushed to {result['branch_url']}")
        print(f"   Commit: {result['commit_sha']}")
        print(f"   Files: {result['files_count']}")
    else:
        print(f"❌ Push failed: {result['errors']}")
        
except GitHubIntegrationError as e:
    print(f"❌ GitHub integration error: {e}")
```

### Crear Pull Request

```python
from github_client import create_github_pull_request

result = await create_github_pull_request(
    mcp_hub_url="http://mcp-hub:8001",
    owner="mi-usuario",
    repo="mi-proyecto",
    title="feat: New feature implementation",
    head_branch="feature/new-feature",
    base_branch="main",
    body="""## Changes
- Implemented feature X
- Added tests
- Updated documentation
""",
    draft=False,
    session_id="session-123",
)

if result["success"]:
    print(f"✅ PR created: {result['pr_url']}")
    print(f"   PR #{result['pr_number']}")
```

---

## 🏗️ Arquitectura

### Flujo de Push

```
Developer Agent
    ↓
github_client.push_code_to_github()
    ↓
MCP Hub (http://mcp-hub:8001)
    ↓
GitHub MCP Plugin
    ↓
MCP Proxy
    ↓
GitHub MCP Server (Go binary)
    ↓
GitHub REST API
```

### Herramientas MCP Utilizadas

| Función | Herramienta MCP | Descripción |
|---------|----------------|-------------|
| `push_code_to_github` | `create_branch` | Crea branch desde base |
| | `push_files` | Push múltiples archivos en batch |
| `create_github_pull_request` | `create_pull_request` | Crea PR en GitHub |

---

## ⚠️ Manejo de Errores

### Excepciones Personalizadas

```python
from github_client.exceptions import (
    GitHubIntegrationError,        # Base exception
    GitHubAuthenticationError,     # Auth failed (401)
    GitHubRepositoryNotFoundError, # Repo not found (404)
    GitHubPushError,              # Push operation failed
)
```

### Ejemplo de Manejo

```python
try:
    result = await push_code_to_github(...)
except GitHubAuthenticationError:
    # Token inválido o sin permisos
    print("❌ Check GITHUB_TOKEN configuration")
except GitHubRepositoryNotFoundError:
    # Repositorio no existe
    print("❌ Repository doesn't exist, create it first")
except GitHubPushError as e:
    # Error en el push
    print(f"❌ Push failed: {e}")
except GitHubIntegrationError as e:
    # Error genérico
    print(f"❌ GitHub integration error: {e}")
```

---

## 🔧 Configuración

### Variables de Entorno Requeridas

En el servicio que use esta librería (ej: Developer Agent):

```bash
# MCP Hub URL
MCP_HUB_URL=http://mcp-hub:8001

# GitHub Configuration (en MCP Hub/Proxy)
GITHUB_TOKEN=PONER_AQUI_EL_TOKEN
GITHUB_MCP_READ_ONLY=0  # 0 = read-write mode
```

### Permisos del Token

El `GITHUB_TOKEN` debe tener los siguientes scopes:

- ✅ `repo` - Full control of repositories
- ✅ `read:org` - Read org and team membership (si es org)
- ✅ `read:user` - Read user profile data

---

## 📊 Response Format

### `push_code_to_github`

```json
{
  "success": true,
  "branch": "feature/new-feature",
  "commit_sha": "abc123def456...",
  "repository_url": "https://github.com/owner/repo",
  "branch_url": "https://github.com/owner/repo/tree/feature/new-feature",
  "files_count": 5,
  "errors": []
}
```

### `create_github_pull_request`

```json
{
  "success": true,
  "pr_url": "https://github.com/owner/repo/pull/123",
  "pr_number": 123,
  "errors": []
}
```

---

## 🧪 Testing

```bash
# Unit tests
pytest tests/

# Integration tests (require GitHub token)
GITHUB_TOKEN=ghp_xxx pytest tests/integration/
```

---

## 📝 Logging

La librería usa el módulo `logging` de Python:

```python
import logging

# Configure logging in your service
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
)

# The library will log:
# - INFO: Operation progress
# - WARNING: Non-critical issues
# - ERROR: Failures with details
```

**Ejemplos de logs:**

```
2025-10-10 15:30:00 - github_client.client - INFO - 🚀 Starting GitHub push | owner=myuser | repo=myrepo | branch=feature/auth | files=3 | session=a3b5c789
2025-10-10 15:30:01 - github_client.client - INFO - 📋 Step 1: Creating branch feature/auth from main
2025-10-10 15:30:02 - github_client.client - INFO - ✅ Branch feature/auth created
2025-10-10 15:30:02 - github_client.client - INFO - 📤 Step 2: Pushing 3 files to feature/auth
2025-10-10 15:30:05 - github_client.client - INFO - ✅ Successfully pushed 3 files | branch=feature/auth | commit_sha=abc123d
```

---

## 🔗 Dependencias

- `httpx>=0.24.0` - Async HTTP client
- Python >= 3.11

---

## 🤝 Uso en Otros Servicios

### Developer Agent

```python
# In graph.py - vcs node
from github_client import push_code_to_github, GitHubIntegrationError

async def vcs_node(state: AgentState):
    # ... prepare files ...
    
    try:
        result = await push_code_to_github(
            mcp_hub_url=MCP_HUB_URL,
            owner=github_owner,
            repo=github_repo,
            branch_name=branch_name,
            commit_message=commit_message,
            files_to_commit=files_to_commit,
            session_id=state.get("session_id"),
        )
        
        if result["success"]:
            state["artifacts"]["github_branch"] = result["branch"]
            state["artifacts"]["github_commit_sha"] = result["commit_sha"]
            state["logs"]["github_push"] = f"✅ Pushed to {result['branch_url']}"
        else:
            state["logs"]["github_push"] = f"❌ Failed: {result['errors']}"
            
    except GitHubIntegrationError as e:
        state["logs"]["github_error"] = str(e)
```

---

## 📚 Referencias

- **GitHub MCP Tools**: Ver `docs/GITHUB_MCP_TOOLS_REFERENCE.md`
- **GitHub MCP Guide**: Ver `docs/GITHUB_MCP_GUIDE.md`
- **MCP Protocol**: https://modelcontextprotocol.org/

---

## 🆚 vs Bitbucket Client

| Aspecto | GitHub Client | Bitbucket Client (Atlassian) |
|---------|---------------|----------------------------|
| **Push** | `push_files` MCP tool | Bitbucket REST API |
| **Branch** | `create_branch` | Bitbucket REST API |
| **PR** | `create_pull_request` | Bitbucket REST API |
| **Auth** | GITHUB_TOKEN | ATLASSIAN_API_TOKEN |
| **Proxy** | MCP Proxy → GitHub MCP | Direct HTTP |

---

## ✅ Ventajas

- ✅ **Unified MCP Interface** - Usa el mismo patrón que Atlassian
- ✅ **Batch Push** - `push_files` permite subir múltiples archivos en un commit
- ✅ **Type Safety** - Excepciones tipadas para mejor error handling
- ✅ **Logging** - Logs detallados para debugging
- ✅ **Async** - Compatible con asyncio para mejor performance
- ✅ **Reusable** - Puede usarse en cualquier servicio de IA-Factory

---

**Última actualización**: 2025-10-10  
**Autor**: IA-Factory Team  
**Licencia**: MIT
