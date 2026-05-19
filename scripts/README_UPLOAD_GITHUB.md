# 📤 Script de Subida Manual a GitHub

Este script permite subir manualmente todos los archivos de un workspace a GitHub usando el MCP (Model Context Protocol).

## 🚀 Uso Rápido

### Ejemplo Básico

```bash
python scripts/upload_workspace_to_github.py \
  --workspace /home/apiux-dev-ia/apps/ai-factory-dev/workspace/9deeae9d-363a-4b3f-864d-8f8ed745e62b \
  --owner tu-usuario-github \
  --repo nombre-del-repositorio
```

### Con Variables de Entorno

```bash
export GITHUB_OWNER=tu-usuario-github
export GITHUB_REPO=nombre-del-repositorio
export GITHUB_BRANCH=main
export PROJECT_ID=tu-project-id  # Opcional, para vault
export USER_ID=tu-user-id         # Opcional, para vault

python scripts/upload_workspace_to_github.py \
  --workspace /home/apiux-dev-ia/apps/ai-factory-dev/workspace/9deeae9d-363a-4b3f-864d-8f8ed745e62b
```

## 📋 Parámetros

### Requeridos

- `--workspace`: Ruta del workspace a subir
- `--owner`: Usuario u organización de GitHub (o variable `GITHUB_OWNER`)
- `--repo`: Nombre del repositorio (o variable `GITHUB_REPO`)

### Opcionales

- `--branch`: Rama donde subir (default: `main` o `GITHUB_BRANCH`)
- `--base-branch`: Rama base para crear nueva rama (default: `main`)
- `--message`: Mensaje de commit personalizado
- `--mcp-hub-url`: URL del MCP Hub (default: `http://mcp-hub:8001` o `MCP_HUB_URL`)
- `--project-id`: ID del proyecto para vault (opcional)
- `--user-id`: ID del usuario para vault (opcional)
- `--no-ensure-repo`: No crear repositorio si no existe
- `--public`: Crear repositorio como público (default: privado)

## 📝 Ejemplos

### Subir a una rama específica

```bash
python scripts/upload_workspace_to_github.py \
  --workspace /ruta/al/workspace \
  --owner mi-usuario \
  --repo mi-proyecto \
  --branch feature/nueva-funcionalidad
```

### Con mensaje de commit personalizado

```bash
python scripts/upload_workspace_to_github.py \
  --workspace /ruta/al/workspace \
  --owner mi-usuario \
  --repo mi-proyecto \
  --message "feat: implementación completa del juego de ajedrez"
```

### Con vault (credenciales desde vault)

```bash
python scripts/upload_workspace_to_github.py \
  --workspace /ruta/al/workspace \
  --owner mi-usuario \
  --repo mi-proyecto \
  --project-id proj-123 \
  --user-id user-456
```

### Repositorio público

```bash
python scripts/upload_workspace_to_github.py \
  --workspace /ruta/al/workspace \
  --owner mi-usuario \
  --repo mi-proyecto \
  --public
```

## 🔍 Qué hace el script

1. **Escanea el workspace**: Recopila todos los archivos (excepto `.artifacts`, `.git`, `__pycache__`, etc.)
2. **Verifica el repositorio**: Crea el repositorio en GitHub si no existe
3. **Crea la rama**: Crea la rama especificada desde la rama base
4. **Sube los archivos**: Sube todos los archivos en un solo commit usando el MCP

## ⚙️ Configuración

### Variables de Entorno

El script puede usar las siguientes variables de entorno:

- `GITHUB_OWNER`: Usuario u organización de GitHub
- `GITHUB_REPO`: Nombre del repositorio
- `GITHUB_BRANCH`: Rama donde subir (default: `main`)
- `MCP_HUB_URL`: URL del MCP Hub (default: `http://mcp-hub:8001`)
- `PROJECT_ID`: ID del proyecto para vault
- `USER_ID`: ID del usuario para vault

### MCP Hub

El script se conecta al MCP Hub para realizar las operaciones. Asegúrate de que:

1. El servicio `mcp-hub` esté corriendo
2. Las credenciales de GitHub estén configuradas (en vault o como `GITHUB_TOKEN`)
3. El MCP Hub tenga acceso al proxy de GitHub

## 🐛 Troubleshooting

### Error: "No se encontraron archivos para subir"

- Verifica que el workspace tenga archivos
- Revisa que no estén todos en directorios excluidos (`.artifacts`, `.git`, etc.)

### Error: "GitHub authentication failed"

- Verifica que las credenciales estén configuradas en vault
- O configura `GITHUB_TOKEN` en el entorno
- Si usas vault, asegúrate de pasar `--project-id` y `--user-id`

### Error: "Repository not found"

- Verifica que el repositorio exista o que tengas permisos para crearlo
- Usa `--no-ensure-repo` si el repositorio ya existe y no quieres crearlo

### Error: "Connection refused" al MCP Hub

- Verifica que el servicio `mcp-hub` esté corriendo
- Revisa la URL con `--mcp-hub-url` si está en otra ubicación

## 📚 Más Información

Para más detalles sobre la integración con GitHub MCP, consulta:
- `docs/GITHUB_MCP_GUIDE.md`
- `services/shared/github-client/README.md`

