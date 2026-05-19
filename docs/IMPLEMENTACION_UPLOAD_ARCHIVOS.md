# 📎 Implementación: Subida de Archivos Adjuntos en el Chat

## 🎯 Objetivo
Permitir a los usuarios adjuntar archivos (documentos e imágenes) en el chat y almacenarlos en MinIO para su posterior procesamiento.

## ✅ Funcionalidades Implementadas

### Frontend
- **Visualización de archivos adjuntos**: Los archivos se muestran en el chat antes y después de enviarlos
- **Vista previa de imágenes**: Las imágenes se muestran directamente en el chat con preview
- **Soporte múltiple**: Se pueden adjuntar varios archivos a la vez
- **Formatos soportados**: PDF, DOC, DOCX, TXT, MD, JSON, XML, CSV, JPG, PNG, GIF, WEBP, SVG

### Backend
- **Endpoint de upload**: `/v1/orchestrator/message/upload` para procesar mensajes con archivos
- **Almacenamiento en MinIO**: Los archivos se guardan automáticamente en MinIO antes de procesar el mensaje
- **Estructura organizada**: Los archivos se organizan por proyecto y conversación

## 🏗️ Arquitectura

### Flujo de Datos
```
Frontend → Nginx (443) → Kong (8080) → Orchestrator (8100) → Storage-Service (8206) → MinIO
```

### Estructura en MinIO
```
proj-{project_id}/
  └── conversations/
      └── {conversation_id}/
          └── attachments/
              └── {timestamp}-{filename}
```

**Ejemplo:**
```
proj-156d8c8a-3ab7-4c51-a3d0-10b37f51f199/
  └── conversations/
      └── 156d8c8a-3ab7-4c51-a3d0-10b37f51f199-pm/
          └── attachments/
              ├── 1763221628402-logoRegistraduria.png
              └── 1763221674468-ArquitecturaAIFactory.png
```

## 📝 Cambios Realizados

### 1. Frontend (`services/frontend/`)

#### Componentes Nuevos
- **`MessageAttachments`**: Componente para mostrar archivos adjuntos en mensajes
  - Soporta vista previa de imágenes
  - Muestra iconos según tipo de archivo
  - Permite descargar/abrir archivos

#### Componentes Modificados
- **`CollapsibleChat`**: Integrado con `MessageAttachments` para mostrar archivos en mensajes
- **`AttachedFilesDropdown`**: Agregada vista previa de imágenes en el dropdown
- **`useOrchestratorSSE`**: 
  - Lógica para enviar archivos usando FormData
  - Si no hay texto, envía "Archivo adjunto" como mensaje por defecto
  - Usa endpoint `/message/upload` cuando hay archivos

### 2. Backend (`services/core/orchestration/orchestrator/`)

#### Nuevo Endpoint
- **`POST /v1/orchestrator/message/upload`**
  - Recibe: `session_id`, `content`, `agent`, `files[]` (multipart/form-data)
  - Proceso:
    1. Sube cada archivo a MinIO vía `storage-service`
    2. Obtiene `storage_key` de cada archivo
    3. Procesa el mensaje con referencias a los archivos subidos

### 3. Storage Service (`services/data/storage-service/`)

#### Nuevo Endpoint
- **`POST /v1/conversations/{conversation_id}/attachments`**
  - Recibe: `file` (UploadFile), `project_id` (Form)
  - Valida que la conversación exista y pertenezca al proyecto
  - Sube el archivo a MinIO con metadata:
    - `conversation_id`
    - `project_id`
    - `filename`
    - `content_type`
    - `sha256` (hash del contenido)
  - Retorna: `storage_key`, `size_bytes`, `sha256`, etc.

### 4. Configuración de Infraestructura

#### Nginx
- **Límite de tamaño**: Aumentado a 500MB (`client_max_body_size 500m`)
  - Archivo: `/etc/nginx/nginx.conf` y `/etc/nginx/sites-available/aifactory`
  - Aplicado globalmente y en `location /v1/`

#### Kong API Gateway
- **Límite de payload**: Aumentado a 500MB (`allowed_payload_size: 500`)
  - Archivo: `services/core/api-layer/kong/kong.yml`
- **Ruta de orchestrator**: Agregada `/v1/orchestrator` con prioridad 20
  - Archivo: `services/core/api-layer/kong/kong.yml`

#### Upstream de Nginx
- **Corrección**: Cambiado de `127.0.0.1:8000` (rest-api) a `127.0.0.1:8080` (Kong)
  - Archivo: `/etc/nginx/conf.d/upstreams.conf`

## 🔧 Detalles Técnicos

### Manejo de Contenido Vacío
Cuando el usuario adjunta archivos sin escribir texto:
- **Frontend**: Envía automáticamente "Archivo adjunto" como mensaje
- **Backend**: Procesa el mensaje normalmente con el texto por defecto

### Metadata en MinIO
Cada archivo incluye:
- `X-Amz-Meta-Project-Id`: ID del proyecto
- `X-Amz-Meta-Conversation-Id`: ID de la conversación
- `X-Amz-Meta-Filename`: Nombre original
- `X-Amz-Meta-Content-Type`: Tipo MIME
- `X-Amz-Meta-Sha256`: Hash SHA256 para integridad

### Versionado
Los buckets en MinIO tienen versionado habilitado para mantener historial de cambios.

## 🧪 Verificación

### Archivos Verificados en MinIO
- ✅ `logoRegistraduria.png` (182 KiB)
- ✅ `ArquitecturaAIFactory.png` (1.7 MiB)
- ✅ Múltiples archivos de prueba (texto e imágenes)

### Estructura Verificada
- ✅ 15 buckets de proyectos creados
- ✅ Estructura `conversations/{conversation_id}/attachments/` funcionando
- ✅ Metadata completa en todos los archivos

## 📊 Estadísticas

- **Buckets creados**: 15 proyectos
- **Archivos almacenados**: Múltiples archivos de prueba y producción
- **Límite de tamaño**: 500MB por archivo
- **Formatos soportados**: 13 tipos de archivo

## 🚀 Próximos Pasos (Opcional)

1. **Procesamiento de archivos**: Implementar lectura y análisis de contenido
2. **Vista previa mejorada**: Soporte para más tipos de archivo
3. **Compresión**: Comprimir imágenes grandes automáticamente
4. **Límites por tipo**: Diferentes límites según tipo de archivo

## 📚 Archivos Clave Modificados

### Frontend
- `src/hooks/useOrchestratorSSE.ts`
- `src/components/ui/message-attachments.tsx` (nuevo)
- `src/components/ui/attached-files-dropdown.tsx`
- `src/components/dashboard/reqagent/CollapsibleChat.tsx`
- `src/app/(protected)/dashboard/reqagent/page.tsx`

### Backend
- `services/core/orchestration/orchestrator/app/endpoints/messages.py`
- `services/data/storage-service/app/main.py`
- `services/data/storage-service/requirements.txt` (agregado `python-multipart`)

### Infraestructura
- `services/core/api-layer/kong/kong.yml`
- `config/nginx.conf`
- `config/nginx-https.conf`
- `/etc/nginx/conf.d/upstreams.conf` (producción)
- `/etc/nginx/sites-available/aifactory` (producción)

---

**Fecha de implementación**: 15 de Noviembre, 2025  
**Estado**: ✅ Completado y verificado

