export type AgentType = 'pm' | 'architect' | 'developer';

export type AgentStatusType =
  | 'idle'
  | 'connecting'
  | 'connected'
  | 'processing'
  | 'typing'
  | 'error'
  | 'disconnected'
  | 'starting';

// Eventos específicos por agente
export type ArchitectEvent =
  | 'architect.session_started'
  | 'architect.prompt_prepared'
  | 'architect.generation_started'
  | 'architect.fallback_attempted'
  | 'architect.generation_completed'
  | 'architect.persistence_started'
  | 'architect.document_persisted'
  | 'architect.indexing_completed'
  | 'architect.response_ready';

export type DeveloperEvent =
  | 'developer.spec_built'
  | 'developer.plan_created'
  | 'developer.retrieval_started'
  | 'developer.retrieval_completed'
  | 'developer.coder_started'
  | 'developer.coder_command'
  | 'developer.coder_completed'
  | 'developer.tests_completed'
  | 'developer.vcs_completed'
  | 'developer.workspace_update';

// Eventos genéricos para PMO (placeholder)
export type PMOEvent = 'pm.message' | 'pm.status' | 'pm.typing';

export type AgentEvent = ArchitectEvent | DeveloperEvent | PMOEvent;

// Target areas para dirigir eventos en la UI
export type TargetArea = 'chat' | 'visual' | 'status' | 'backlog';

// Payload real de SSE - Estructura unificada MVP
export interface SSEPayload {
  agent: 'architect' | 'developer' | 'pm';
  event: string;
  session_id: string;  // Ahora requerido para el orquestador
  timestamp?: string;
  data: {
    type: 'message' | 'status' | 'backlog_update' | 'workspace_update';
    targetArea: TargetArea;
    content?: string;
    isUser?: boolean;
    status?: AgentStatusType;
    title?: string;        // Para eventos de feedback visual
    description?: string;  // Para eventos de feedback visual
    shouldSwitchToArchitect?: boolean;
    shouldSwitchToDeveloper?: boolean;
    backlog?: any;         // 🔥 Estructura del backlog
    artifacts?: any[];     // 🔥 Artifacts de Jira
    is_spinner_diagrams?: boolean;  // 🔥 Bandera para activar spinner de diagramas
    workspace_snapshot?: WorkspaceSnapshot;
    workspace_upload?: WorkspaceUploadMetadata | null;
    files_changed?: string[];
    diff_patch?: string;
    [key: string]: unknown;    // Para compatibilidad con datos adicionales
  };
}

// Payload legacy (mantener para compatibilidad)
export interface LegacySSEPayload {
  agent: 'architect' | 'developer' | 'pm';
  event: string;
  session_id?: string;  // Para architect
  thread_id?: string;   // Para developer
  data: Record<string, unknown>;
}

export interface AgentMessage {
  id: string;
  agent: AgentType;
  event: string;
  content: string;
  timestamp: Date;
  data?: Record<string, unknown>;
  attachedFiles?: AttachedFile[];
  targetArea?: TargetArea;  // Nuevo campo para dirigir el mensaje
}

export interface DeveloperProgressInfo {
  currentItem?: number;           // Número del item actual (1-based)
  totalItems?: number;            // Total de items en el plan
  currentItemTitle?: string;      // Título del item actual
  currentPhase?: string;          // Fase actual: retrieval, composer, coder, validator, finalizer
  phasesSeen?: string[];          // Fases detectadas según eventos recibidos
  phasesCompleted?: string[];     // Fases completadas según eventos recibidos
}

export interface AgentStatus {
  agent: AgentType;
  status: AgentStatusType;
  lastSeen: Date;
  error?: string;
  currentEvent?: string;
  isSpinnerDiagrams?: boolean;  // 🔥 Bandera para controlar spinner de diagramas
  progress?: number;  // 🔥 Progreso 0-100 para indicar avance de ejecución
  developerProgress?: DeveloperProgressInfo;  // 🔥 Info de progreso del developer
}

export interface AttachedFile {
  id: string;
  file: File;
  name: string;
  size: number;
  type: string;
}

export interface AgentConnection {
  eventSource: EventSource | null;
  status: AgentStatusType;
  lastReconnect: Date;
  reconnectAttempts: number;
}

export interface AgentSSEConfig {
  baseUrl: string;
  reconnectInterval: number;
  maxReconnectAttempts: number;
  timeout: number;
}

// Parámetros de conexión para cada agente (Legacy)
export interface AgentConnectionParams {
  sessionId?: string;  // Para architect
  threadId?: string;   // Para developer
  projectId?: string;  // Para PMO
}

// Parámetros del orquestador unificado (MVP)
export interface OrchestratorConnectionParams {
  sessionId: string;  // Requerido para el orquestador
  projectId?: string; // ID del proyecto activo
}

// Interface para feedback visual
export interface VisualFeedback {
  agent: AgentType;
  title: string;
  description?: string;
  status: AgentStatusType; // Usar el tipo unificado
}

// Mapeo de eventos a estados de UI
export const EVENT_TO_STATUS_MAP: Record<string, AgentStatusType> = {
  // Architect events
  'architect.session_started': 'processing',
  'architect.prompt_prepared': 'processing',
  'architect.generation_started': 'typing',
  'architect.fallback_attempted': 'processing',
  'architect.generation_completed': 'processing',
  'architect.persistence_started': 'processing',
  'architect.document_persisted': 'processing',
  'architect.indexing_completed': 'processing',
  'architect.response_ready': 'connected',

  // Developer events
  'developer.spec_built': 'processing',
  'developer.plan_created': 'processing',
  'developer.retrieval_started': 'processing',
  'developer.retrieval_completed': 'processing',
  'developer.composer_started': 'processing',
  'developer.composer_completed': 'processing',
  'developer.coder_started': 'typing',
  'developer.coder_item_started': 'typing',
  'developer.coder_item_completed': 'processing',
  'developer.coder_command': 'processing',
  'developer.coder_completed': 'processing',
  'developer.tests_completed': 'processing',
  'developer.finalizer_vcs_skipped': 'processing',
  'developer.finalizer_completed': 'connected',
  'developer.vcs_completed': 'connected',
  'developer.workspace_update': 'connected',

  // PMO events (placeholder)
  'pm.message': 'connected',
  'pm.status': 'connected',
  'pm.typing': 'typing',
};

export interface WorkspaceTreeNode {
  name: string;
  path: string;
  type: 'folder' | 'file';
  size?: number | null;
  children?: WorkspaceTreeNode[];
}

export interface WorkspaceStats {
  total_files?: number;
  total_directories?: number;
  generated_at?: string;
}

export interface WorkspaceSampledFile {
  path: string;
  size?: number | null;
  content?: string;
}

export interface WorkspaceSnapshot {
  tree?: WorkspaceTreeNode | null;
  stats?: WorkspaceStats;
  sampled_files?: WorkspaceSampledFile[];
}

export interface WorkspaceUploadFile {
  path: string;
  object_name: string;
  size: number;
  content_type?: string;
}

export interface WorkspaceUploadMetadata {
  bucket: string;
  prefix: string;
  uploaded_count: number;
  total_bytes: number;
  files: WorkspaceUploadFile[];
}

export interface GitHubInfo {
  repository?: string;
  branch?: string;
  branch_url?: string;
  commit_sha?: string;
  pr_url?: string;
  pr_number?: number;
  files_count?: number;
}

export interface DeveloperWorkspaceData {
  snapshot: WorkspaceSnapshot | null;
  upload: WorkspaceUploadMetadata | null;
  filesChanged: string[];
  diffPatch?: string | null;
  github?: GitHubInfo | null;
}
