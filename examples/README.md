# 📂 GitHub MCP - Ejemplos de Código

Esta carpeta contiene ejemplos prácticos para usar el GitHub MCP.

---

## 📜 Archivos Disponibles

### 1. `github_mcp_curl_examples.sh` ⭐

Script Bash interactivo con múltiples ejemplos usando `curl`.

**Características**:
- ✅ Menú interactivo
- ✅ 12 ejemplos individuales
- ✅ Flujo completo automatizado
- ✅ Validaciones y mensajes con colores
- ✅ Fácil de usar

**Uso**:
```bash
# Menú interactivo
./github_mcp_curl_examples.sh

# Comandos directos
./github_mcp_curl_examples.sh check    # Verificar conexión
./github_mcp_curl_examples.sh user     # Ver usuario
./github_mcp_curl_examples.sh full     # Flujo completo
```

**Antes de ejecutar**: Edita el archivo y cambia `GITHUB_USER="tu-usuario"` por tu usuario real de GitHub.

---

### 2. `github_mcp_create_project.py`

Script Python completo que crea un proyecto Node.js desde cero.

**Lo que hace**:
1. ✅ Crea repositorio en GitHub
2. ✅ Sube 8 archivos (package.json, src/, tests/, Docker, etc.)
3. ✅ Crea branch `develop`
4. ✅ Actualiza README con documentación
5. ✅ Crea 5 issues para el backlog
6. ✅ Crea Pull Request

**Uso**:
```bash
# 1. Editar configuración
nano github_mcp_create_project.py
# Cambiar:
# GITHUB_USER = "tu-usuario"
# REPO_NAME = "nombre-proyecto"

# 2. Ejecutar
python3 github_mcp_create_project.py
```

**Resultado**: Un proyecto completo listo para desarrollar en GitHub.

---

## 🚀 Quick Start

### Opción 1: Script Bash (Más Rápido)

```bash
cd /home/apiux-dev-ia/apps/ai-factory/examples

# Editar usuario
sed -i 's/tu-usuario/MI-USUARIO-GITHUB/g' github_mcp_curl_examples.sh

# Ejecutar
./github_mcp_curl_examples.sh
```

### Opción 2: Script Python (Más Completo)

```bash
cd /home/apiux-dev-ia/apps/ai-factory/examples

# Editar configuración
nano github_mcp_create_project.py
# Cambiar GITHUB_USER y REPO_NAME

# Ejecutar
python3 github_mcp_create_project.py
```

---

## 📖 Documentación Relacionada

- [README_GITHUB_MCP.md](../docs/README_GITHUB_MCP.md) - Índice general
- [GITHUB_MCP_QUICK_START.md](../docs/GITHUB_MCP_QUICK_START.md) - Guía rápida
- [GITHUB_MCP_GUIDE.md](../docs/GITHUB_MCP_GUIDE.md) - Guía completa
- [GITHUB_MCP_TOOLS_REFERENCE.md](../docs/GITHUB_MCP_TOOLS_REFERENCE.md) - Referencia de herramientas

---

## 💡 Ejemplos Rápidos

### Crear Repo desde Terminal

```bash
curl -X POST http://localhost:8001/mcp/tools/call \
  -H "Content-Type: application/json" \
  -d '{
    "name": "create_repository",
    "arguments": {
      "name": "test-repo",
      "private": false,
      "auto_init": true
    }
  }' | jq
```

### Subir Archivo

```bash
curl -X POST http://localhost:8001/mcp/tools/call \
  -H "Content-Type: application/json" \
  -d '{
    "name": "push_files",
    "arguments": {
      "owner": "tu-usuario",
      "repo": "test-repo",
      "branch": "main",
      "message": "Initial commit",
      "files": [{"path": "README.md", "content": "# Test"}]
    }
  }' | jq
```

---

## 🎯 ¿Cuál Script Usar?

| Necesitas | Usa | Por qué |
|-----------|-----|---------|
| Probar rápidamente | `github_mcp_curl_examples.sh` | Menú interactivo, fácil |
| Ver ejemplos individuales | `github_mcp_curl_examples.sh` | 12 ejemplos listos |
| Crear proyecto completo | `github_mcp_create_project.py` | Automatización completa |
| Integrar en tu app | `github_mcp_create_project.py` | Base para tu código |

---

## 🔧 Requisitos

### Para ambos scripts:

- ✅ MCP Hub corriendo (`docker compose ps`)
- ✅ GITHUB_TOKEN configurado en `.env`
- ✅ Token con scopes: `repo`, `read:org`, `read:user`

### Específicos:

**Script Bash**:
- `curl` instalado
- `jq` instalado (opcional pero recomendado)

**Script Python**:
- Python 3.x
- `requests` library: `pip install requests`

---

## 🐛 Troubleshooting

### Script Bash no es ejecutable

```bash
chmod +x github_mcp_curl_examples.sh
```

### Error de conexión

```bash
# Verificar que MCP Hub esté corriendo
curl http://localhost:8001/health

# Si no responde:
cd /home/apiux-dev-ia/apps/ai-factory
docker compose up -d mcp-hub mcp-proxy
```

### Error "Bad credentials"

```bash
# Verificar token
cd /home/apiux-dev-ia/apps/ai-factory
grep GITHUB_TOKEN .env

# Si no está o es inválido:
# 1. Crear nuevo token: https://github.com/settings/tokens
# 2. Agregar a .env: GITHUB_TOKEN=ghp_...
# 3. Reiniciar: docker compose restart mcp-proxy mcp-hub
```

---

## 📝 Personalización

### Modificar Script Bash

Edita las variables al inicio:

```bash
# Líneas 23-25
MCP_HUB_URL="http://localhost:8001"
GITHUB_USER="tu-usuario"
REPO_NAME="demo-mcp-project"
```

### Modificar Script Python

Edita las constantes:

```python
# Líneas 17-19
MCP_HUB_URL = "http://localhost:8001"
GITHUB_USER = "tu-usuario"
REPO_NAME = "demo-nodejs-api"
```

---

## 🎓 Aprender Más

1. **Ejecuta los scripts** - La mejor forma de aprender
2. **Lee el código** - Están bien comentados
3. **Experimenta** - Cambia parámetros y ve qué pasa
4. **Lee la documentación** - Ver carpeta `docs/`

---

## 📞 Ayuda

Si tienes problemas:

1. Verifica logs: `docker logs ia-factory-mcp-hub`
2. Health check: `curl http://localhost:8001/health | jq`
3. Revisa [GITHUB_MCP_QUICK_START.md](../docs/GITHUB_MCP_QUICK_START.md)

---

Happy coding! 🚀

