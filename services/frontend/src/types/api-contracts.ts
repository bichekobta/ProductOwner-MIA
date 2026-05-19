/**
 * API Contracts - Contrato entre Frontend y Backend
 * 
 * Este archivo define el contrato de comunicación entre el frontend y el backend REST API.
 * Debe mantenerse sincronizado con los schemas del backend.
 * 
 * @module api-contracts
 */

import { AgentType, AgentStatusType, TargetArea } from './agent-types';

// ============================================
// CONFIGURACIÓN
// ============================================

/**
 * URL base de la API del backend
 */
export const API_BASE_URL = process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8000';

/**
 * Versión de la API
 */
export const API_VERSION = 'v1';

/**
 * URL completa de la API con versión
 */
export const API_URL = `${API_BASE_URL}/${API_VERSION}`;

// ============================================
// TIPOS COMUNES
// ============================================

/**
 * Respuesta estándar de la API para operaciones exitosas
 */
export interface ApiSuccessResponse<T = unknown> {
  success: true;
  data: T;
  timestamp: string;
}

/**
 * Respuesta estándar de la API para errores
 */
export interface ApiErrorResponse {
  success: false;
  error: {
    code: string;
    message: string;
    details?: Record<string, unknown>;
  };
  timestamp: string;
}

/**
 * Tipo genérico para cualquier respuesta de la API
 */
export type ApiResponse<T = unknown> = ApiSuccessResponse<T> | ApiErrorResponse;

// ============================================
// ORQUESTADOR - REQUEST/RESPONSE
// ============================================

/**
 * Request para enviar un mensaje al orquestador
 * 
 * @endpoint POST /v1/orchestrator/message
 */
export interface SendMessageRequest {
  /** Contenido del mensaje del usuario */
  message: string;
  /** Agente al que se dirige el mensaje */
  agent: AgentType;
  /** ID de sesión único */
  session_id: string;
  /** ID del proyecto activo */
  project_id?: string;
  /** Archivos adjuntos (opcional) */
  files?: File[];
  /** Metadata adicional (opcional) */
  metadata?: Record<string, unknown>;
}

/**
 * Response después de enviar un mensaje
 */
export interface SendMessageResponse {
  /** ID único del mensaje */
  message_id: string;
  /** Confirmación de recepción */
  received: boolean;
  /** Timestamp ISO 8601 */
  timestamp: string;
  /** ID de sesión */
  session_id: string;
}

// ============================================
// SSE (Server-Sent Events)
// ============================================

/**
 * Evento SSE enviado por el backend vía stream
 * 
 * @endpoint GET /v1/orchestrator/stream?session_id={id}
 */
export interface SSEEvent {
  /** Agente que genera el evento */
  agent: AgentType;
  /** Tipo de evento (ej: "pm.message", "architect.thinking") */
  event: string;
  /** ID de sesión */
  session_id: string;
  /** Timestamp ISO 8601 */
  timestamp: string;
  /** Payload del evento */
  data: SSEEventData;
}

/**
 * Datos del evento SSE
 */
export interface SSEEventData {
  /** Tipo de dato */
  type: 'message' | 'status' | 'visual' | 'error' | 'backlog_update';  // 🔥 Agregado backlog_update
  /** Área de destino en la UI */
  targetArea: TargetArea;
  /** Contenido del mensaje (si aplica) */
  content?: string;
  /** Título (para eventos visuales) */
  title?: string;
  /** Descripción (para eventos visuales) */
  description?: string;
  /** Estado del agente */
  status?: AgentStatusType;
  /** Progreso 0-100 (opcional) */
  progress?: number;
  /** Indica si debe cambiar al tab de Architect */
  shouldSwitchToArchitect?: boolean;
  /** Indica si debe cambiar al tab de Developer */
  shouldSwitchToDeveloper?: boolean;
  /** Estructura del backlog (épicas, historias, tareas) */
  backlog?: any;
  /** Artifacts creados en Jira */
  artifacts?: any[];
  /** Metadata adicional */
  metadata?: Record<string, unknown>;
}

// ============================================
// PROYECTOS
// ============================================

/**
 * Proyecto en el sistema
 */
export interface Project {
  /** ID único del proyecto */
  id: string;
  /** Nombre del proyecto */
  name: string;
  /** Descripción del proyecto */
  description?: string;
  /** Estado del proyecto */
  status: 'active' | 'completed' | 'archived';
  /** Fecha de creación ISO 8601 */
  created_at: string;
  /** Fecha de última actualización ISO 8601 */
  updated_at: string;
  /** Metadata adicional */
  metadata?: Record<string, unknown>;
}

/**
 * Request para crear un proyecto
 * 
 * @endpoint POST /v1/projects
 */
export interface CreateProjectRequest {
  /** Nombre del proyecto */
  name: string;
  /** Descripción (opcional) */
  description?: string;
  /** Metadata adicional (opcional) */
  metadata?: Record<string, unknown>;
}

/**
 * Request para actualizar un proyecto
 * 
 * @endpoint PATCH /v1/projects/{id}
 */
export interface UpdateProjectRequest {
  /** Nuevo nombre (opcional) */
  name?: string;
  /** Nueva descripción (opcional) */
  description?: string;
  /** Nuevo estado (opcional) */
  status?: 'active' | 'completed' | 'archived';
  /** Metadata adicional (opcional) */
  metadata?: Record<string, unknown>;
}

/**
 * Response al listar proyectos
 * 
 * @endpoint GET /v1/projects
 */
export interface ListProjectsResponse {
  /** Lista de proyectos */
  projects: Project[];
  /** Total de proyectos */
  total: number;
  /** Página actual (si aplica paginación) */
  page?: number;
  /** Items por página (si aplica paginación) */
  per_page?: number;
}

// ============================================
// SESIONES
// ============================================

/**
 * Sesión de conversación con los agentes
 */
export interface Session {
  /** ID único de la sesión */
  id: string;
  /** ID del proyecto asociado */
  project_id: string;
  /** Estado de la sesión */
  status: 'active' | 'completed' | 'expired';
  /** Fecha de creación ISO 8601 */
  created_at: string;
  /** Fecha de última actividad ISO 8601 */
  last_activity: string;
  /** Metadata adicional */
  metadata?: Record<string, unknown>;
}

/**
 * Request para crear una sesión
 * 
 * @endpoint POST /v1/sessions
 */
export interface CreateSessionRequest {
  /** ID del proyecto */
  project_id: string;
  /** Metadata adicional (opcional) */
  metadata?: Record<string, unknown>;
}

// ============================================
// HEALTH CHECK
// ============================================

/**
 * Response del health check
 * 
 * @endpoint GET /v1/health
 */
export interface HealthCheckResponse {
  /** Estado del servicio */
  status: 'ok' | 'degraded' | 'down';
  /** Timestamp ISO 8601 */
  timestamp: string;
  /** Versión del servicio */
  version: string;
  /** Servicios disponibles */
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

// ============================================
// ENDPOINTS - MAPA DE RUTAS
// ============================================

/**
 * Mapa de endpoints de la API
 * 
 * Facilita el acceso a las rutas y evita hardcodear URLs
 */
export const API_ENDPOINTS = {
  /** Endpoints del orquestador */
  orchestrator: {
    /** Stream SSE de eventos */
    stream: (sessionId: string) => `${API_URL}/orchestrator/stream?session_id=${sessionId}`,
    /** Enviar mensaje */
    message: `${API_URL}/orchestrator/message`,
    /** Health check del orquestador */
    health: `${API_URL}/orchestrator/health`,
  },

  /** Endpoints de proyectos */
  projects: {
    /** Listar todos los proyectos */
    list: `${API_URL}/projects`,
    /** Crear proyecto */
    create: `${API_URL}/projects`,
    /** Obtener proyecto por ID */
    get: (id: string) => `${API_URL}/projects/${id}`,
    /** Actualizar proyecto */
    update: (id: string) => `${API_URL}/projects/${id}`,
    /** Eliminar proyecto */
    delete: (id: string) => `${API_URL}/projects/${id}`,
  },

  /** Endpoints de sesiones */
  sessions: {
    /** Listar sesiones */
    list: `${API_URL}/sessions`,
    /** Crear sesión */
    create: `${API_URL}/sessions`,
    /** Obtener sesión por ID */
    get: (id: string) => `${API_URL}/sessions/${id}`,
    /** Cerrar sesión */
    close: (id: string) => `${API_URL}/sessions/${id}/close`,
  },

  /** Endpoints del agente Owner (PMO) */
  owner: {
    /** Enviar mensaje de conversación */
    conversation: `${API_URL}/owner/conversation`,
    /** Subir documentos */
    uploadDocuments: `${API_URL}/owner/upload-documents`,
    /** Exportar requirements como markdown */
    exportRequirements: (sessionId: string) => `${API_URL}/owner/export-requirements?session_id=${sessionId}`,
    /** Previsualizar user stories */
    previewStories: (sessionId: string) => `${API_URL}/owner/preview-stories?session_id=${sessionId}`,
    /** Actualizar requirement específico */
    updateRequirement: `${API_URL}/owner/update-requirement`,
  },

  /** Endpoints del agente Architect */
  architect: {
    /** Ejecutar diseño de arquitectura */
    execute: `${API_URL}/architect/execute`,
    /** Health check del architect */
    health: `${API_URL}/architect/health`,
    /** Stream SSE del architect */
    stream: (sessionId: string) => `${API_URL}/architect/stream?session_id=${sessionId}`,
  },

  /** Endpoints del agente Developer */
  developer: {
    /** Ejecutar tarea de desarrollo */
    run: `${API_URL}/developer/run`,
    /** Health check del developer */
    health: `${API_URL}/developer/health`,
    /** Stream SSE del developer */
    stream: (threadId: string) => `${API_URL}/developer/stream?thread_id=${threadId}`,
  },

  /** Health check general */
  health: `${API_URL}/health`,
} as const;

// ============================================
// VALIDADORES
// ============================================

/**
 * Valida si una respuesta es exitosa
 * 
 * @param response - Respuesta de la API
 * @returns true si la respuesta es exitosa
 */
export function isSuccessResponse<T>(
  response: ApiResponse<T>
): response is ApiSuccessResponse<T> {
  return response.success === true;
}

/**
 * Valida si una respuesta es un error
 * 
 * @param response - Respuesta de la API
 * @returns true si la respuesta es un error
 */
export function isErrorResponse(
  response: ApiResponse
): response is ApiErrorResponse {
  return response.success === false;
}

/**
 * Valida si un evento SSE es válido
 * 
 * @param data - Datos a validar
 * @returns true si es un evento SSE válido
 */
export function isValidSSEEvent(data: unknown): data is SSEEvent {
  if (typeof data !== 'object' || data === null) return false;

  const event = data as Partial<SSEEvent>;

  return (
    typeof event.agent === 'string' &&
    ['pm', 'architect', 'developer'].includes(event.agent) &&
    typeof event.event === 'string' &&
    typeof event.session_id === 'string' &&
    typeof event.data === 'object' &&
    event.data !== null
  );
}

// ============================================
// HELPERS
// ============================================

/**
 * Construye headers para requests HTTP
 * 
 * @param includeAuth - Si incluir headers de autenticación (futuro)
 * @returns Headers HTTP
 */
export function buildHeaders(includeAuth = false): HeadersInit {
  const headers: HeadersInit = {
    'Content-Type': 'application/json',
    'Accept': 'application/json',
  };

  // Autenticación será implementada en el futuro cuando sea necesario
  // Placeholder para cuando se implemente:
  // if (includeAuth) {
  //   const token = getAuthToken(); // Implementar esta función
  //   if (token) {
  //     headers['Authorization'] = `Bearer ${token}`;
  //   }
  // }

  return headers;
}

/**
 * Maneja errores de fetch
 * 
 * @param error - Error capturado
 * @returns Mensaje de error formateado
 */
export function handleFetchError(error: unknown): string {
  if (error instanceof Error) {
    return error.message;
  }
  return 'Error desconocido al comunicarse con el servidor';
}

/**
 * Extrae mensaje de error de una respuesta de error
 * 
 * @param response - Respuesta de error de la API
 * @returns Mensaje de error
 */
export function extractErrorMessage(response: ApiErrorResponse): string {
  return response.error.message || 'Error desconocido';
}

// ============================================
// TIPOS PARA EL BACKEND (Referencia)
// ============================================

/**
 * NOTA: Esta sección documenta los tipos que el backend debería implementar.
 * 
 * El backend (Python/FastAPI) debería tener schemas equivalentes:
 * 
 * ```python
 * # Backend - schemas.py
 * 
 * from pydantic import BaseModel
 * from typing import Literal, Optional, Dict, Any
 * from datetime import datetime
 * 
 * class SendMessageRequest(BaseModel):
 *     message: str
 *     agent: Literal['pm', 'architect', 'developer']
 *     session_id: str
 *     files: Optional[list] = None
 *     metadata: Optional[Dict[str, Any]] = None
 * 
 * class SendMessageResponse(BaseModel):
 *     message_id: str
 *     received: bool
 *     timestamp: datetime
 *     session_id: str
 * 
 * class SSEEvent(BaseModel):
 *     agent: Literal['pm', 'architect', 'developer']
 *     event: str
 *     session_id: str
 *     timestamp: datetime
 *     data: Dict[str, Any]
 * 
 * # ... etc
 * ```
 * 
 * El backend debería exponer estos schemas vía OpenAPI/Swagger en:
 * GET /openapi.json
 * 
 * Esto permite generar tipos automáticamente:
 * npx openapi-typescript http://localhost:8000/openapi.json -o src/types/api-generated.ts
 */
