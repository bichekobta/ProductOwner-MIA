# Script de Subida Manual a GitHub con Eventos al Frontend

Este script permite subir manualmente un proyecto a GitHub usando las credenciales almacenadas en el vault, y emite eventos SSE al frontend para mostrar el progreso en tiempo real.

## 🎯 Características

- ✅ Obtiene credenciales de GitHub automáticamente del vault
- ✅ Sube todos los archivos del proyecto a GitHub
- ✅ Crea el repositorio si no existe
- ✅ Emite eventos SSE al frontend en tiempo real
- ✅ Actualiza el workspace del developer con información de GitHub
- ✅ Compatible con el flujo normal del developer agent

## 📋 Requisitos Previos

1. **Credenciales de GitHub en el Vault**: Debes tener credenciales de GitHub almacenadas en el vault para el proyecto
2. **Session ID**: Necesitas un session_id activo para emitir eventos al frontend
3. **Frontend conectado**: El frontend debe estar conectado al SSE stream de esa sesión

## 🚀 Uso Rápido

### Opción 1: Make Target (Recomendado)

```bash
# Desde el host
cd /home/apiux-dev-ia/apps/ai-factory-dev
make upload-cattle
```

El target te pedirá el `session_id` y confirmará la configuración antes de subir.

### Opción 2: Ejecución Directa

```bash
# Desde el host
docker exec -it ia-factory-developer-agent python /scripts/upload_project_to_github_with_events.py \
    --workspace /workspace/b20c8cfb-240d-4fb7-9c0c-ea7f0e9f062f \
    --project-id b20c8cfb-240d-4fb7-9c0c-ea7f0e9f062f \
    --session-id <TU_SESSION_ID> \
    --repo-name cattle-management-system
```

### Opción 3: Desde Dentro del Contenedor

```bash
# Primero, entrar al contenedor
docker exec -it ia-factory-developer-agent bash

# Luego ejecutar el script
python /scripts/upload_project_to_github_with_events.py \
    --workspace /workspace/b20c8cfb-240d-4fb7-9c0c-ea7f0e9f062f \
    --project-id b20c8cfb-240d-4fb7-9c0c-ea7f0e9f062f \
    --session-id <TU_SESSION_ID> \
    --repo-name cattle-management-system
```

## 📖 Parámetros

| Parámetro | Requerido | Descripción | Default |
|-----------|-----------|-------------|---------|
| `--workspace` | ✅ Sí | Ruta del workspace a subir | - |
| `--project-id` | ✅ Sí | ID del proyecto (para vault) | - |
| `--session-id` | ✅ Sí | ID de la sesión (para eventos SSE) | - |
| `--user-id` | ❌ No | ID del usuario | `manual-upload` |
| `--repo-name` | ❌ No | Nombre del repositorio | Nombre del workspace |
| `--branch` | ❌ No | Nombre de la rama | `main` |

## 🔑 Obtener el Session ID

### Opción 1: Desde el Frontend

Abre el navegador en las DevTools (F12) y en la consola ejecuta:

```javascript
// Buscar el session_id en el localStorage
localStorage.getItem('session_id')

// O buscar en las peticiones de red
// Busca peticiones a /v1/orchestrator/stream y verás el session_id en la URL
```

### Opción 2: Crear una Nueva Sesión

```bash
# Crear una nueva sesión a través del API
curl -X POST http://localhost:8202/v1/orchestrator/sessions \
  -H "Content-Type: application/json" \
  -d '{
    "project_id": "b20c8cfb-240d-4fb7-9c0c-ea7f0e9f062f",
    "project_name": "Cattle Management System",
    "user_id": "manual-upload"
  }'
```

La respuesta incluirá el `session_id`.

## 📡 Eventos Emitidos al Frontend

El script emite los siguientes eventos SSE que el frontend puede escuchar:

1. **developer.github_auth_started**
   ```json
   {
     "type": "status",
     "targetArea": "chat",
     "content": "🔐 Obteniendo credenciales de GitHub..."
   }
   ```

2. **developer.scanning_workspace**
   ```json
   {
     "type": "status",
     "targetArea": "chat",
     "content": "📁 Escaneando workspace..."
   }
   ```

3. **developer.repository_created** / **developer.repository_exists**
   ```json
   {
     "type": "message",
     "targetArea": "chat",
     "content": "✅ Repositorio creado: https://github.com/..."
   }
   ```

4. **developer.pushing_to_github**
   ```json
   {
     "type": "status",
     "targetArea": "chat",
     "content": "🚀 Subiendo archivos a GitHub..."
   }
   ```

5. **developer.finalizer_completed** (Evento principal)
   ```json
   {
     "type": "status",
     "targetArea": "visual",
     "success": true,
     "vcs": "github",
     "branch": "main",
     "repository": "username/cattle-management-system",
     "files_count": 25,
     "branch_url": "https://github.com/username/repo/tree/main",
     "commit_sha": "abc123...",
     "pr_created": false
   }
   ```

6. **developer.github_upload_success**
   ```json
   {
     "type": "message",
     "targetArea": "chat",
     "content": "✅ Código subido exitosamente a GitHub!..."
   }
   ```

## 🎨 Vista en el Frontend

El frontend recibirá automáticamente estos eventos y:

- 📊 Actualizará el estado del workspace del developer
- 💬 Mostrará mensajes en el chat
- 🔗 Mostrará los enlaces al repositorio de GitHub
- ✅ Indicará cuando la subida esté completa

## 🔧 Configuración de Credenciales

### Agregar Credenciales de GitHub al Vault

```bash
# Opción 1: A través del API
curl -X POST http://localhost:8205/v1/vault/credentials \
  -H "Content-Type: application/json" \
  -d '{
    "project_id": "b20c8cfb-240d-4fb7-9c0c-ea7f0e9f062f",
    "user_id": "manual-upload",
    "type": "github",
    "credentials": {
      "username": "tu-usuario-github",
      "token": "ghp_tuTokenDeGitHub"
    }
  }'

# Opción 2: Usar el archivo secrets/
# 1. Crea el archivo: secrets/github_token
# 2. Pega tu token de GitHub
# 3. El vault lo leerá automáticamente
```

### Crear un Token de GitHub

1. Ve a GitHub → Settings → Developer settings → Personal access tokens
2. Generate new token (classic)
3. Selecciona los permisos:
   - ✅ `repo` (Full control of private repositories)
   - ✅ `workflow` (Update GitHub Action workflows)
4. Copia el token generado

## 🐛 Troubleshooting

### Error: "No se pudieron obtener las credenciales de GitHub"

**Solución**: Asegúrate de que las credenciales estén en el vault:

```bash
# Verificar si existen credenciales
curl http://localhost:8205/v1/vault/credentials?project_id=b20c8cfb-240d-4fb7-9c0c-ea7f0e9f062f&type=github
```

### Error: "session_id is required"

**Solución**: Asegúrate de pasar el parámetro `--session-id` con un session_id válido.

### Error: "No active listeners for session"

**Solución**: El frontend no está conectado al SSE stream. Abre el frontend y asegúrate de que esté conectado antes de ejecutar el script.

### El frontend no muestra los eventos

**Solución**: 
1. Verifica que el session_id sea el mismo que usa el frontend
2. Abre las DevTools del navegador y revisa la pestaña Network para ver si el SSE stream está activo
3. Revisa la consola del navegador para ver si hay errores

## 📚 Ejemplos de Uso

### Ejemplo 1: Subida Básica

```bash
make upload-cattle
# Ingresa el session_id cuando se te solicite
```

### Ejemplo 2: Con Nombre de Repositorio Personalizado

```bash
docker exec -it ia-factory-developer-agent python /scripts/upload_project_to_github_with_events.py \
    --workspace /workspace/b20c8cfb-240d-4fb7-9c0c-ea7f0e9f062f \
    --project-id b20c8cfb-240d-4fb7-9c0c-ea7f0e9f062f \
    --session-id sess-123 \
    --repo-name my-cattle-project \
    --branch develop
```

### Ejemplo 3: Con Variables de Entorno

```bash
export SESSION_ID=sess-123
export REPO_NAME=cattle-system
export BRANCH=main

docker exec -it ia-factory-developer-agent python /scripts/upload_project_to_github_with_events.py \
    --workspace /workspace/b20c8cfb-240d-4fb7-9c0c-ea7f0e9f062f \
    --project-id b20c8cfb-240d-4fb7-9c0c-ea7f0e9f062f \
    --session-id $SESSION_ID \
    --repo-name $REPO_NAME \
    --branch $BRANCH
```

## 🔗 Archivos Relacionados

- **Script principal**: `scripts/upload_project_to_github_with_events.py`
- **Make target**: `make upload-cattle`
- **Endpoint de eventos**: `services/core/orchestration/orchestrator/app/endpoints/stream.py`
- **Frontend SSE**: `services/frontend/src/hooks/useOrchestratorSSE.ts`

## 📝 Notas

- El script usa las mismas funciones que el developer agent (`push_code_to_github`, `ensure_github_repository`)
- Los eventos emitidos son compatibles con el flujo normal del developer agent
- El frontend puede distinguir entre subidas automáticas y manuales por el `user_id` y el `event`
- El workspace del developer se actualiza automáticamente con la información de GitHub

## 🎉 ¡Listo!

Ahora puedes subir tu proyecto a GitHub de forma manual y ver el progreso en tiempo real en el frontend.
