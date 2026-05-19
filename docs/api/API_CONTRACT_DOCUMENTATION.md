# 📋 API Contract Documentation

## 🎯 Propósito

Este documento describe el contrato de comunicación entre el **frontend** (Next.js/TypeScript) y el **backend** (REST API).

Mantener este contrato sincronizado entre ambos lados es **crítico** para evitar bugs y facilitar la integración.

---

## 📁 Ubicación de Archivos

### Frontend
```
src/types/api-contracts.ts    ← Tipos TypeScript
```

### Backend (Recomendado)
```python
# FastAPI + Pydantic
backend/app/schemas/api_contracts.py    ← Schemas Pydantic
backend/app/main.py                      ← Expone /openapi.json
```

---

## 🔄 Flujo de Comunicación

```
┌─────────────┐                         ┌──────────────┐
│   Frontend  │  ─────HTTP POST────────>│   Backend    │
│  (Next.js)  │                         │  (REST API)  │
│             │  <────SSE Stream────────│              │
└─────────────┘                         └──────────────┘
       │                                       │
       │ Types:                                │ Schemas:
       │ api-contracts.ts                      │ api_contracts.py
       └───────────────────────────────────────┘
                  Deben estar sincronizados
```

---

## 🔗 Endpoints Principales

### 1. Orquestador

#### `POST /v1/orchestrator/message`
Enviar mensaje a un agente.

**Request:**
```typescript
{
  message: string;
  agent: 'pm' | 'architect' | 'developer';
  session_id: string;
  files?: File[];
  metadata?: Record<string, unknown>;
}
```

**Response:**
```typescript
{
  message_id: string;
  received: boolean;
  timestamp: string;  // ISO 8601
  session_id: string;
}
```

**Ejemplo:**
```typescript
import { API_ENDPOINTS, SendMessageRequest } from '@/types/api-contracts';

const request: SendMessageRequest = {
  message: "Necesito crear una calculadora",
  agent: "pm",
  session_id: "sess-123",
};

const response = await fetch(API_ENDPOINTS.orchestrator.message, {
  method: 'POST',
  headers: { 'Content-Type': 'application/json' },
  body: JSON.stringify(request)
});
```

---

#### `GET /v1/orchestrator/stream?session_id={id}`
Stream SSE de eventos en tiempo real.

**Response Stream (SSE):**
```typescript
// Cada evento:
{
  agent: 'pm' | 'architect' | 'developer';
  event: string;  // ej: "pm.message"
  session_id: string;
  timestamp: string;  // ISO 8601
  data: {
    type: 'message' | 'status' | 'visual' | 'error';
    targetArea: 'chat' | 'visual' | 'status';
    content?: string;
    status?: AgentStatusType;
    // ... más campos
  }
}
```

**Ejemplo:**
```typescript
import { API_ENDPOINTS, SSEEvent } from '@/types/api-contracts';

const eventSource = new EventSource(
  API_ENDPOINTS.orchestrator.stream('sess-123')
);

eventSource.onmessage = (event) => {
  const data: SSEEvent = JSON.parse(event.data);
  console.log('Evento recibido:', data);
};
```

---

### 2. Proyectos

#### `GET /v1/projects`
Listar todos los proyectos.

**Response:**
```typescript
{
  projects: Project[];
  total: number;
  page?: number;
  per_page?: number;
}
```

#### `POST /v1/projects`
Crear un proyecto.

**Request:**
```typescript
{
  name: string;
  description?: string;
  metadata?: Record<string, unknown>;
}
```

**Response:**
```typescript
Project  // Ver definición abajo
```

#### `GET /v1/projects/{id}`
Obtener un proyecto por ID.

**Response:**
```typescript
Project
```

#### `PATCH /v1/projects/{id}`
Actualizar un proyecto.

**Request:**
```typescript
{
  name?: string;
  description?: string;
  status?: 'active' | 'completed' | 'archived';
  metadata?: Record<string, unknown>;
}
```

#### `DELETE /v1/projects/{id}`
Eliminar un proyecto.

**Response:**
```typescript
{
  success: boolean;
  message: string;
}
```

---

### 3. Sesiones

#### `POST /v1/sessions`
Crear una sesión de conversación.

**Request:**
```typescript
{
  project_id: string;
  metadata?: Record<string, unknown>;
}
```

**Response:**
```typescript
Session  // Ver definición abajo
```

#### `POST /v1/sessions/{id}/close`
Cerrar una sesión.

**Response:**
```typescript
{
  success: boolean;
  closed_at: string;  // ISO 8601
}
```

---

### 4. Health Check

#### `GET /v1/health`
Verificar estado del servicio.

**Response:**
```typescript
{
  status: 'ok' | 'degraded' | 'down';
  timestamp: string;
  version: string;
  services?: {
    database?: 'ok' | 'down';
    orchestrator?: 'ok' | 'down';
    agents?: {
      pm?: 'ok' | 'down';
      architect?: 'ok' | 'down';
      developer?: 'ok' | 'down';
    };
  };
}
```

---

## 📊 Tipos de Datos

### Project
```typescript
{
  id: string;
  name: string;
  description?: string;
  status: 'active' | 'completed' | 'archived';
  created_at: string;  // ISO 8601
  updated_at: string;  // ISO 8601
  metadata?: Record<string, unknown>;
}
```

### Session
```typescript
{
  id: string;
  project_id: string;
  status: 'active' | 'completed' | 'expired';
  created_at: string;  // ISO 8601
  last_activity: string;  // ISO 8601
  metadata?: Record<string, unknown>;
}
```

### SSEEvent
```typescript
{
  agent: 'pm' | 'architect' | 'developer';
  event: string;
  session_id: string;
  timestamp: string;  // ISO 8601
  data: SSEEventData;
}
```

### SSEEventData
```typescript
{
  type: 'message' | 'status' | 'visual' | 'error';
  targetArea: 'chat' | 'visual' | 'status';
  content?: string;
  title?: string;
  description?: string;
  status?: AgentStatusType;
  progress?: number;  // 0-100
  shouldSwitchToArchitect?: boolean;
  shouldSwitchToDeveloper?: boolean;
  metadata?: Record<string, unknown>;
}
```

---

## 🔐 Autenticación (Futuro)

Actualmente no hay autenticación. En el futuro:

```typescript
// Headers con autenticación
{
  'Authorization': 'Bearer <token>',
  'Content-Type': 'application/json'
}
```

---

## 🛠️ Uso en el Frontend

### Ejemplo Completo: Enviar Mensaje

```typescript
import {
  API_ENDPOINTS,
  SendMessageRequest,
  SendMessageResponse,
  buildHeaders,
  handleFetchError,
} from '@/types/api-contracts';

async function sendMessage(
  agent: 'pm' | 'architect' | 'developer',
  message: string,
  sessionId: string
): Promise<SendMessageResponse> {
  try {
    const request: SendMessageRequest = {
      message,
      agent,
      session_id: sessionId,
    };

    const response = await fetch(API_ENDPOINTS.orchestrator.message, {
      method: 'POST',
      headers: buildHeaders(),
      body: JSON.stringify(request),
    });

    if (!response.ok) {
      throw new Error(`HTTP ${response.status}: ${response.statusText}`);
    }

    const data: SendMessageResponse = await response.json();
    return data;
  } catch (error) {
    throw new Error(handleFetchError(error));
  }
}
```

### Ejemplo: Conectar a SSE Stream

```typescript
import {
  API_ENDPOINTS,
  SSEEvent,
  isValidSSEEvent,
} from '@/types/api-contracts';

function connectToOrchestrator(
  sessionId: string,
  onEvent: (event: SSEEvent) => void
): EventSource {
  const url = API_ENDPOINTS.orchestrator.stream(sessionId);
  const eventSource = new EventSource(url);

  eventSource.onmessage = (event) => {
    try {
      const data = JSON.parse(event.data);

      if (isValidSSEEvent(data)) {
        onEvent(data);
      } else {
        console.warn('Invalid SSE event:', data);
      }
    } catch (error) {
      console.error('Error parsing SSE event:', error);
    }
  };

  eventSource.onerror = (error) => {
    console.error('SSE connection error:', error);
  };

  return eventSource;
}
```

---

## 🔄 Sincronización con Backend

### Opción 1: Manual (Actual)

Frontend y backend deben mantener manualmente los tipos sincronizados.

**Pros:**
- ✅ Control total
- ✅ No requiere herramientas adicionales

**Contras:**
- ⚠️ Propenso a desincronización
- ⚠️ Requiere disciplina del equipo

---

### Opción 2: OpenAPI/Swagger (Recomendado)

Backend expone schema OpenAPI, frontend genera tipos automáticamente.

**Backend (FastAPI):**
```python
from fastapi import FastAPI

app = FastAPI(
    title="AI Factory API",
    version="1.0.0",
    openapi_url="/openapi.json"
)

# FastAPI genera automáticamente OpenAPI docs
```

**Frontend:**
```bash
# Instalar generador
pnpm add -D openapi-typescript

# Generar tipos desde backend
npx openapi-typescript http://localhost:8000/openapi.json -o src/types/api-generated.ts

# Usar tipos generados
import { paths } from '@/types/api-generated';
type SendMessageRequest = paths['/v1/orchestrator/message']['post']['requestBody']['content']['application/json'];
```

**Pros:**
- ✅ Sincronización automática
- ✅ Menos errores
- ✅ Documentación gratis (Swagger UI)

**Contras:**
- ⚠️ Requiere configuración inicial
- ⚠️ Backend debe exponer OpenAPI

---

## ✅ Checklist de Integración

Cuando integres con el backend, verifica:

### Backend
- [ ] Implementa todos los endpoints documentados
- [ ] Usa los mismos tipos de datos
- [ ] Responde con los mismos campos
- [ ] Timestamps en formato ISO 8601
- [ ] Expone `/openapi.json` (opcional pero recomendado)
- [ ] Soporta CORS para el frontend
- [ ] Health check responde correctamente

### Frontend
- [ ] Usa tipos de `api-contracts.ts`
- [ ] Valida respuestas con helpers
- [ ] Maneja errores correctamente
- [ ] Usa `API_ENDPOINTS` en lugar de URLs hardcodeadas
- [ ] Parsea eventos SSE correctamente
- [ ] Muestra errores al usuario

---

## 🐛 Troubleshooting

### Error: CORS
```
Access to fetch at 'http://localhost:8000/v1/...' from origin 'http://localhost:3000' has been blocked by CORS policy
```

**Solución (Backend):**
```python
from fastapi.middleware.cors import CORSMiddleware

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000"],  # Frontend URL
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
```

### Error: Invalid SSE Event
```
Invalid SSE event: {...}
```

**Solución:**
- Verifica que el backend envíe eventos con la estructura correcta
- Usa `isValidSSEEvent()` para debuggear qué campo falta

### Error: Type Mismatch
```
Type 'string' is not assignable to type 'AgentType'
```

**Solución:**
- Verifica que el valor sea uno de: `'pm' | 'architect' | 'developer'`
- Usa type guards para validar datos del backend

---

## 📚 Recursos

### Documentación
- TypeScript Handbook: https://www.typescriptlang.org/docs/
- FastAPI: https://fastapi.tiangolo.com/
- Pydantic: https://docs.pydantic.dev/
- Server-Sent Events: https://developer.mozilla.org/en-US/docs/Web/API/Server-sent_events

### Herramientas
- OpenAPI TypeScript: https://github.com/drwpow/openapi-typescript
- Swagger UI: https://swagger.io/tools/swagger-ui/

---

## 🎯 Próximos Pasos

1. **Backend**: Implementar endpoints según este contrato
2. **Backend**: Exponer `/openapi.json` (recomendado)
3. **Frontend**: Reemplazar URLs hardcodeadas con `API_ENDPOINTS`
4. **Testing**: Probar integración end-to-end
5. **Docs**: Mantener este documento actualizado

---

**Creado**: 2025-10-01  
**Versión**: 1.0  
**Estado**: Contrato definido, listo para implementación backend
