"use client";

import { useState, useCallback, useRef, useEffect, useMemo } from 'react';
import {
  AgentType,
  AgentMessage,
  AgentStatus,
  AgentConnection,
  AgentSSEConfig,
  OrchestratorConnectionParams,
  SSEPayload,
  AgentStatusType,
  EVENT_TO_STATUS_MAP,
  VisualFeedback,
  AttachedFile,
  DeveloperWorkspaceData,
  DeveloperProgressInfo,
} from '@/types/agent-types';
import { mockOrchestrator } from '@/services/mock-orchestrator';
import { getClientApiBaseUrl } from '@/lib/api';
import { typingStore } from '@/store/typing-store';

// Helper to get base URL with HTTPS detection
const getDefaultBaseUrl = (): string => {
  if (typeof window !== 'undefined') {
    const envUrl = process.env.NEXT_PUBLIC_API_URL;
    if (envUrl) {
      try {
        const url = new URL(envUrl);
        // If page is HTTPS, force API URL to HTTPS (prevents Mixed Content)
        if (window.location.protocol === 'https:' && url.protocol === 'http:') {
          url.protocol = 'https:';
          return url.toString().replace(/\/$/, '');
        }
        return envUrl.replace(/\/$/, '');
      } catch {
        return window.location.origin;
      }
    }
    return window.location.origin;
  }
  return process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8000';
};

const DEFAULT_CONFIG: AgentSSEConfig = {
  baseUrl: getDefaultBaseUrl(),
  reconnectInterval: 3000,
  maxReconnectAttempts: 5,
  timeout: 600000, // 10 minutes - allow for long-running operations (Confluence, Jira, Atlassian integration)
};

const USE_MOCK_MODE = process.env.NEXT_PUBLIC_USE_MOCK === 'true';

// ============================================================================
// 🔒 STATE MACHINE FORMAL: Matriz de transiciones válidas de estado
// ============================================================================
// Define qué transiciones de estado son permitidas para evitar estados inválidos
// y condiciones de carrera. Solo las transiciones listadas aquí son válidas.
const VALID_STATE_TRANSITIONS: Record<AgentStatusType, AgentStatusType[]> = {
  'idle': ['connecting', 'connected', 'typing', 'error'],
  'connecting': ['connected', 'error', 'disconnected'],
  'connected': ['typing', 'processing', 'error', 'disconnected', 'idle'],
  'processing': ['connected', 'typing', 'error', 'disconnected'],
  'typing': ['connected', 'processing', 'error', 'disconnected'], // typing solo puede cambiar a connected cuando llega mensaje
  'error': ['idle', 'connecting', 'connected'],
  'disconnected': ['idle', 'connecting'],
  'starting': ['processing', 'typing', 'error', 'disconnected'],
};

/**
 * Verifica si una transición de estado es válida según la state machine
 * @param from Estado actual
 * @param to Estado deseado
 * @returns true si la transición es válida, false en caso contrario
 */
function isValidStateTransition(from: AgentStatusType, to: AgentStatusType): boolean {
  const allowedTransitions = VALID_STATE_TRANSITIONS[from] || [];
  return allowedTransitions.includes(to);
}

// ============================================================================
// 🔒 TYPING LOCK: Sistema de protección sin tiempo
// ============================================================================
// El typing se activa al enviar mensaje y solo se desactiva al recibir mensaje real

interface UseOrchestratorSSEProps extends Partial<AgentSSEConfig> {
  params: OrchestratorConnectionParams;
  onAgentSwitch?: (agent: AgentType) => void;
  onAgentTransitionRequest?: (fromAgent: AgentType, toAgent: AgentType) => void;
}

interface SSEMessage {
  id: string;
  agent: AgentType;
  event: string;
  timestamp: string;
  data: {
    type: string;
    content: string;
    isUser: boolean;
  };
}

async function loadConversationHistory(sessionId: string, projectId: string | null | undefined, baseUrl: string): Promise<SSEMessage[]> {
  try {
    // 🔥 FIX: Use projectId to list all conversations for the project
    // Backend saves conversations with format: {session_id}-{agent}
    // But we need to find them by projectId since sessionId can change
    if (!projectId) {
      console.log('⚠️ No projectId available, cannot load history');
      return [];
    }
    
    // Paso 1: Listar todas las conversaciones del proyecto
    const conversationsUrl = `${baseUrl}/v1/projects/${projectId}/conversations`;
    console.log(`📥 Loading conversations for project: ${projectId}`, {
      url: conversationsUrl,
      baseUrl
    });
    
    const conversationsResponse = await fetch(conversationsUrl);
    
    if (!conversationsResponse.ok) {
      const errorText = await conversationsResponse.text();
      console.error('⚠️ Failed to load conversations:', {
        status: conversationsResponse.status,
        statusText: conversationsResponse.statusText,
        error: errorText,
        url: conversationsUrl
      });
      return [];
    }
    
    const conversations = await conversationsResponse.json();
    console.log(`✅ Found ${conversations.length} conversations for project`, conversations);
    
    // Mapeo de agentes del backend a agentes del frontend
    // El backend guarda con alias: 'pm', 'architect', 'developer'
    const agentMap: Record<string, AgentType> = {
      'project_manager': 'pm',      // Valor legacy en BD
      'software_architect': 'architect', // Valor legacy en BD
      'pm': 'pm',                  // Valor actual
      'architect': 'architect',       // Valor actual
      'developer': 'developer',       // Valor actual
      'system': 'developer',          // Para mensajes del sistema
    };
    
    // Paso 2: Cargar mensajes de todas las conversaciones en paralelo
    const responses = await Promise.all(
      conversations.map(async (conv: { id: string; agent: string }) => {
        try {
          const frontendAgent = agentMap[conv.agent] || 'pm';
          console.log(`📥 Loading messages for conversation ${conv.id} (agent: ${conv.agent} -> ${frontendAgent})`);
          
          const response = await fetch(`${baseUrl}/v1/conversations/${conv.id}/messages`);
          if (response.ok) {
            const messages = await response.json();
            return { agent: frontendAgent, conversationId: conv.id, messages };
          }
          return { agent: frontendAgent, conversationId: conv.id, messages: [] };
        } catch (error) {
          console.error(`Error loading messages for conversation ${conv.id}:`, error);
          const frontendAgent = agentMap[conv.agent] || 'pm';
          return { agent: frontendAgent, conversationId: conv.id, messages: [] };
        }
      })
    );
    
    // Mapeo de roles de BD a agentes del frontend
    const roleToAgentMap: Record<string, AgentType> = {
      'project_manager_agent': 'pm',
      'software_architect_agent': 'architect',
      'system': 'developer',
      'user': 'pm',
    };
    
    // Combinar todos los mensajes de todas las conversaciones
    const allMessages: SSEMessage[] = [];
    responses.forEach(({ agent, messages }) => {
      messages.forEach((msg: { id: string; role: string; created_at: string | number | Date; content: string; }, index: number) => {
        const msgAgent = msg.role === 'user' ? agent : roleToAgentMap[msg.role] || agent;
        
        // 🚀 CORRECCIÓN AQUÍ: Convertir siempre la fecha a ISO string
        let validTimestamp: string;
        if (msg.created_at instanceof Date) {
            validTimestamp = msg.created_at.toISOString();
        } else if (typeof msg.created_at === 'number') {
            // Asumiendo que si es número, son milisegundos (típico)
            validTimestamp = new Date(msg.created_at).toISOString();
        } else if (typeof msg.created_at === 'string' && msg.created_at) {
            validTimestamp = msg.created_at;
        } else {
            // Fallback si la fecha es nula, undefined o un string vacío
            validTimestamp = new Date().toISOString();
        }

         allMessages.push({
          id: `${msg.id || index}`,
          agent: msgAgent as AgentType,
          event: `${msg.role}.message`,
          timestamp: validTimestamp, // ⬅️ Usamos el valor ya convertido a string
          data: {
            type: 'message',
            content: msg.content,
            isUser: msg.role === 'user',
           }
         });
      });
    });
    
    // Ordenar por timestamp
    allMessages.sort((a, b) => 
      new Date(a.timestamp).getTime() - new Date(b.timestamp).getTime()
    );
    
    return allMessages;
  } catch (error) {
    console.error('Error loading conversation history:', error);
    return [];
  }
}

type GenericBacklog = {
  epics?: any[];
  stories?: any[];
  tasks?: any[];
  [key: string]: any;
};

const ensureArray = <T>(value: T[] | undefined | null): T[] => {
  return Array.isArray(value) ? value : [];
};

function normalizeBacklogPayload(rawBacklog: unknown): GenericBacklog | null {
  if (!rawBacklog || typeof rawBacklog !== 'object' || Array.isArray(rawBacklog)) {
    return null;
  }

  const backlog = rawBacklog as GenericBacklog;

  return {
    ...backlog,
    epics: ensureArray(backlog.epics).filter(Boolean),
    stories: ensureArray(backlog.stories).filter(Boolean),
    tasks: ensureArray(backlog.tasks).filter(Boolean),
  };
}

export function useOrchestratorSSE({ params, onAgentSwitch, onAgentTransitionRequest, ...configOverrides }: UseOrchestratorSSEProps) {
  const finalConfig = useMemo(() => ({ ...DEFAULT_CONFIG, ...configOverrides }), [configOverrides]);
  const isMockMode = USE_MOCK_MODE;
  const [resolvedSessionId, setResolvedSessionId] = useState(params.sessionId);
  const sessionIdRef = useRef<string | null>(params.sessionId ?? null);
  const projectIdRef = useRef<string | null>(params.projectId ?? null);
  const connectAttemptRef = useRef(0);
  const onAgentSwitchRef = useRef(onAgentSwitch);
  const onAgentTransitionRequestRef = useRef(onAgentTransitionRequest);

  const computeClientBaseUrl = useCallback((): string => {
    return getClientApiBaseUrl(finalConfig.baseUrl);
  }, [finalConfig.baseUrl]);

  // Estados principales
  const [messages, setMessages] = useState<Record<AgentType, AgentMessage[]>>({
    pm: [],
    architect: [],
    developer: [],
  });

  const [agentStatus, setAgentStatus] = useState<Record<AgentType, AgentStatus>>({
    pm: { agent: 'pm', status: 'idle', lastSeen: new Date() },
    architect: { agent: 'architect', status: 'idle', lastSeen: new Date() },
    developer: { agent: 'developer', status: 'idle', lastSeen: new Date() },
  });

  // Estado unificado de conexión (un solo SSE)
  const [isConnected, setIsConnected] = useState<boolean>(false);

  // Estados de feedback visual
  const [visualFeedback, setVisualFeedback] = useState<Record<AgentType, VisualFeedback | null>>({
    pm: null,
    architect: null,
    developer: null,
  });
  
  // 🔥 Estado para backlog del PMO
  const [backlog, setBacklog] = useState<any>(null);
  const [showBacklog, setShowBacklog] = useState<boolean>(false);  // Flag para mostrar/ocultar sidebar
  
  // 🔥 Estado para diagrama funcional del Owner
  const [ownerDiagram, setOwnerDiagram] = useState<{
    functional?: string;
    metadata?: any;
  } | null>(null);
  
  // 🔥 Estado para diagramas del Architect
  const [architectDiagrams, setArchitectDiagrams] = useState<{
    architecture?: string;
    database?: string;
    sequence?: string;
    components?: string;
    metadata?: any;
  } | null>(null);
  const [developerWorkspace, setDeveloperWorkspace] = useState<DeveloperWorkspaceData | null>(null);
  
  // 🔥 Funciones de persistencia en localStorage
  const getStorageKey = useCallback((key: string) => {
    const sessionId = resolvedSessionId || params.sessionId;
    const projectId = params.projectId;
    return `ia-factory_${projectId}_${sessionId}_${key}`;
  }, [resolvedSessionId, params.sessionId, params.projectId]);

  // Guardar backlog en localStorage
  const persistBacklog = useCallback((backlogData: any) => {
    if (!backlogData) return;
    try {
      const key = getStorageKey('backlog');
      localStorage.setItem(key, JSON.stringify(backlogData));
      console.log('💾 Backlog persisted to localStorage');
    } catch (error) {
      console.error('❌ Failed to persist backlog:', error);
    }
  }, [getStorageKey]);

  // Cargar backlog desde localStorage
  const loadBacklogFromStorage = useCallback((): any | null => {
    try {
      const key = getStorageKey('backlog');
      const stored = localStorage.getItem(key);
      if (stored) {
        const parsed = JSON.parse(stored);
        console.log('📂 Backlog loaded from localStorage');
        return parsed;
      }
    } catch (error) {
      console.error('❌ Failed to load backlog from localStorage:', error);
    }
    return null;
  }, [getStorageKey]);

  // Guardar diagrama del Owner en localStorage
  const persistOwnerDiagram = useCallback((diagram: any) => {
    if (!diagram) return;
    try {
      const key = getStorageKey('owner_diagram');
      localStorage.setItem(key, JSON.stringify(diagram));
      console.log('💾 Owner diagram persisted to localStorage');
    } catch (error) {
      console.error('❌ Failed to persist owner diagram:', error);
    }
  }, [getStorageKey]);

  // Cargar diagrama del Owner desde localStorage
  const loadOwnerDiagramFromStorage = useCallback((): any | null => {
    try {
      const key = getStorageKey('owner_diagram');
      const stored = localStorage.getItem(key);
      if (stored) {
        const parsed = JSON.parse(stored);
        console.log('📂 Owner diagram loaded from localStorage');
        return parsed;
      }
    } catch (error) {
      console.error('❌ Failed to load owner diagram from localStorage:', error);
    }
    return null;
  }, [getStorageKey]);

  // Guardar diagramas del Architect en localStorage
  const persistDiagrams = useCallback((diagrams: any) => {
    if (!diagrams) return;
    try {
      const key = getStorageKey('diagrams');
      localStorage.setItem(key, JSON.stringify(diagrams));
      console.log('💾 Diagrams persisted to localStorage');
    } catch (error) {
      console.error('❌ Failed to persist diagrams:', error);
    }
  }, [getStorageKey]);

  // Cargar diagramas del Architect desde localStorage
  const loadDiagramsFromStorage = useCallback((): any | null => {
    try {
      const key = getStorageKey('diagrams');
      const stored = localStorage.getItem(key);
      if (stored) {
        const parsed = JSON.parse(stored);
        console.log('📂 Diagrams loaded from localStorage');
        return parsed;
      }
    } catch (error) {
      console.error('❌ Failed to load diagrams from localStorage:', error);
    }
    return null;
  }, [getStorageKey]);

  // Guardar workspace del Developer en localStorage
  const persistDeveloperWorkspace = useCallback((workspace: any) => {
    if (!workspace) return;
    try {
      const key = getStorageKey('developer_workspace');
      localStorage.setItem(key, JSON.stringify(workspace));
      console.log('💾 Developer workspace persisted to localStorage');
    } catch (error) {
      console.error('❌ Failed to persist developer workspace:', error);
    }
  }, [getStorageKey]);

  // Cargar workspace del Developer desde localStorage
  const loadDeveloperWorkspaceFromStorage = useCallback((): any | null => {
    try {
      const key = getStorageKey('developer_workspace');
      const stored = localStorage.getItem(key);
      if (stored) {
        const parsed = JSON.parse(stored);
        console.log('📂 Developer workspace loaded from localStorage');
        return parsed;
      }
    } catch (error) {
      console.error('❌ Failed to load developer workspace from localStorage:', error);
    }
    return null;
  }, [getStorageKey]);

  // Cargar datos desde el backend (storage-service)
  const loadDataFromBackend = useCallback(async (sessionId: string) => {
    if (isMockMode) return;

    try {
      const baseUrl = computeClientBaseUrl();
      const projectId = projectIdRef.current;

      // 🔥 IMPORTANTE: Backlog ahora se guarda a nivel de proyecto (persistente)
      if (projectId) {
        try {
          const backlogResponse = await fetch(`${baseUrl}/v1/projects/${projectId}/backlog`, {
            method: 'GET',
            headers: { 'Content-Type': 'application/json' },
          });

          if (backlogResponse.ok) {
            const backlogResult = await backlogResponse.json();
            const backlogData = backlogResult.backlog;

            if (backlogData && Object.keys(backlogData).length > 0) {
              setBacklog(backlogData);
              persistBacklog(backlogData);
              console.log('📋 Backlog loaded from project storage (persistent)');
            }
          } else if (backlogResponse.status !== 404) {
            console.warn('⚠️ Failed to load backlog from project storage:', backlogResponse.status);
          }
        } catch (error) {
          console.error('❌ Error loading backlog from project storage:', error);
        }
      } else {
        console.warn('⚠️ No projectId available, cannot load backlog');
      }

      // 🔥 IMPORTANTE: Diagramas ahora se guardan a nivel de proyecto (persistente)
      if (projectId) {
        try {
          const diagramsResponse = await fetch(`${baseUrl}/v1/projects/${projectId}/diagrams`, {
            method: 'GET',
            headers: { 'Content-Type': 'application/json' },
          });

          if (diagramsResponse.ok) {
            const diagramsResult = await diagramsResponse.json();
            const diagramsData = diagramsResult.diagrams;

            if (diagramsData && Object.keys(diagramsData).length > 0) {
              // Mapear diagramas al formato esperado por el frontend
              const mappedDiagrams = {
                architecture: diagramsData.diagram_architecture || diagramsData.architecture,
                database: diagramsData.diagram_database || diagramsData.database,
                sequence: diagramsData.diagram_sequence || diagramsData.sequence,
                components: diagramsData.diagram_components || diagramsData.components,
                metadata: diagramsData.metadata || diagramsData.diagrams_metadata || {},
              };
              
              // Detectar si hay diagrama funcional del Owner
              if (diagramsData.functional) {
                const ownerDiagramData = {
                  functional: diagramsData.functional,
                  metadata: diagramsData.metadata || {},
                };
                setOwnerDiagram(ownerDiagramData);
                persistOwnerDiagram(ownerDiagramData);
                console.log('📊 Owner functional diagram loaded from project storage');
              }
              
              // Detectar si hay diagramas del Architect
              if (mappedDiagrams.architecture || mappedDiagrams.database || mappedDiagrams.sequence || mappedDiagrams.components) {
                setArchitectDiagrams(mappedDiagrams);
                persistDiagrams(mappedDiagrams);
                console.log('📊 Architect diagrams loaded from project storage');
              }
            }
          } else if (diagramsResponse.status !== 404) {
            console.warn('⚠️ Failed to load diagrams from project storage:', diagramsResponse.status);
          }
        } catch (error) {
          console.error('❌ Error loading diagrams from project storage:', error);
        }
      }

      // 🔥 NUEVO: Cargar workspace del Developer desde backend
      if (projectId) {
        try {
          const workspaceResponse = await fetch(`${baseUrl}/v1/projects/${projectId}/workspace`, {
            method: 'GET',
            headers: { 'Content-Type': 'application/json' },
          });

          if (workspaceResponse.ok) {
            const workspaceResult = await workspaceResponse.json();
            const workspaceData = workspaceResult.workspace;

            if (workspaceData && Object.keys(workspaceData).length > 0) {
              setDeveloperWorkspace(workspaceData);
              persistDeveloperWorkspace(workspaceData);
              console.log('💻 Developer workspace loaded from project storage | files=%s',
                workspaceData.snapshot?.stats?.total_files || 0
              );
            }
          } else if (workspaceResponse.status !== 404) {
            console.warn('⚠️ Failed to load workspace from project storage:', workspaceResponse.status);
          }
        } catch (error) {
          console.error('❌ Error loading workspace from project storage:', error);
        }
      }
    } catch (error) {
      console.error('❌ Failed to load data from backend:', error);
    }
  }, [isMockMode, computeClientBaseUrl, persistBacklog, persistDiagrams, persistOwnerDiagram, persistDeveloperWorkspace]);
  
  // 🔥 Reset backlog y showBacklog cuando cambia el proyecto o sesión
  useEffect(() => {
    // Limpiar localStorage anterior
    if (params.projectId && params.sessionId) {
      const oldKey = getStorageKey('backlog');
      localStorage.removeItem(oldKey);
      const oldDiagramsKey = getStorageKey('diagrams');
      localStorage.removeItem(oldDiagramsKey);
      const oldWorkspaceKey = getStorageKey('developer_workspace');
      localStorage.removeItem(oldWorkspaceKey);
    }
    
    setBacklog(null);
    setShowBacklog(false);
    setArchitectDiagrams(null);
    setDeveloperWorkspace(null);
    
    // ⚠️ NO resetear mensajes aquí - se hace en el useEffect de loadHistory
    // para evitar race condition que borre el historial cargado
    
    console.log('🔄 Reset state (backlog, diagrams, workspace) - new project/session');
    
    // Cargar datos persistentes al cambiar sesión/proyecto
    if (params.sessionId && params.projectId) {
      // Primero intentar desde localStorage (más rápido)
      const storedBacklog = loadBacklogFromStorage();
      const storedOwnerDiagram = loadOwnerDiagramFromStorage();
      const storedDiagrams = loadDiagramsFromStorage();
      const storedWorkspace = loadDeveloperWorkspaceFromStorage();
      
      if (storedBacklog) {
        setBacklog(storedBacklog);
        console.log('📂 Restored backlog from localStorage');
      }
      
      if (storedOwnerDiagram) {
        setOwnerDiagram(storedOwnerDiagram);
        console.log('📂 Restored owner diagram from localStorage');
      }
      
      if (storedDiagrams) {
        setArchitectDiagrams(storedDiagrams);
        console.log('📂 Restored diagrams from localStorage');
      }
      
      if (storedWorkspace) {
        setDeveloperWorkspace(storedWorkspace);
        console.log('📂 Restored developer workspace from localStorage');
      }
      
      // Luego cargar desde backend (más actualizado)
      loadDataFromBackend(params.sessionId);
    }
  }, [params.projectId, params.sessionId, getStorageKey, loadBacklogFromStorage, loadOwnerDiagramFromStorage, loadDiagramsFromStorage, loadDeveloperWorkspaceFromStorage, loadDataFromBackend]);

  // 🔥 Reset backlog y showBacklog cuando cambia el proyecto o sesión
  useEffect(() => {
    // Limpiar localStorage anterior
    if (params.projectId && params.sessionId) {
      const oldKey = getStorageKey('backlog');
      localStorage.removeItem(oldKey);
      const oldDiagramsKey = getStorageKey('diagrams');
      localStorage.removeItem(oldDiagramsKey);
      const oldWorkspaceKey = getStorageKey('developer_workspace');
      localStorage.removeItem(oldWorkspaceKey);
    }
    
    setBacklog(null);
    setShowBacklog(false);
    setArchitectDiagrams(null);
    setDeveloperWorkspace(null);
    
    // ⚠️ NO resetear mensajes aquí - se hace en el useEffect de loadHistory
    // para evitar race condition que borre el historial cargado
    
    console.log('🔄 Reset state (backlog, diagrams, workspace) - new project/session');
    
    // Cargar datos persistentes al cambiar sesión/proyecto
    if (params.sessionId && params.projectId) {
      // Primero intentar desde localStorage (más rápido)
      const storedBacklog = loadBacklogFromStorage();
      const storedOwnerDiagram = loadOwnerDiagramFromStorage();
      const storedDiagrams = loadDiagramsFromStorage();
      const storedWorkspace = loadDeveloperWorkspaceFromStorage();
      
      if (storedBacklog) {
        setBacklog(storedBacklog);
        console.log('📂 Restored backlog from localStorage');
      }
      
      if (storedOwnerDiagram) {
        setOwnerDiagram(storedOwnerDiagram);
        console.log('📂 Restored owner diagram from localStorage');
      }
      
      if (storedDiagrams) {
        setArchitectDiagrams(storedDiagrams);
        console.log('📂 Restored diagrams from localStorage');
      }
      
      if (storedWorkspace) {
        setDeveloperWorkspace(storedWorkspace);
        console.log('📂 Restored developer workspace from localStorage');
      }
      
      // Luego cargar desde backend (más actualizado)
      loadDataFromBackend(params.sessionId);
    }
  }, [params.projectId, params.sessionId, getStorageKey, loadBacklogFromStorage, loadOwnerDiagramFromStorage, loadDiagramsFromStorage, loadDeveloperWorkspaceFromStorage, loadDataFromBackend]);

  // Referencias para la conexión unificada
  const connection = useRef<AgentConnection>({
    eventSource: null,
    status: 'idle',
    lastReconnect: new Date(),
    reconnectAttempts: 0
  });

  const reconnectTimeout = useRef<NodeJS.Timeout | null>(null);

  // ============================================================================
  // 🔒 TYPING LOCK: Usar store global NO reactivo
  // ============================================================================
  // El typing y typingLock ahora se manejan en typingStore
  // NO usar refs ni useState para typing - usar typingStore

  // ============================================================================
  // 📝 PIPELINE UNIFICADO DE LOGS
  // ============================================================================
  /**
   * Función estandarizada para logs del pipeline de typing
   * Formato: [Typing-Pipeline] agent=<A> | current=<C> | incoming=<I> | action=<X> | reason=<Y>
   */
  const logTypingPipeline = useCallback((
    agent: AgentType,
    current: AgentStatusType | string,
    incoming: AgentStatusType | string,
    action: string,
    reason: string
  ) => {
    console.log(
      `[Typing-Pipeline] agent=${agent} | current=${current} | incoming=${incoming} | action=${action} | reason=${reason}`
    );
  }, []);

  // Estados de visualización de dummies
  const [showPMODummy, setShowPMODummy] = useState<boolean>(false);
  const [showArchitectDummy, setShowArchitectDummy] = useState<boolean>(false);
  const updateResolvedSession = useCallback((sessionId: string | null) => {
    if (!sessionId) {
      return;
    }
    sessionIdRef.current = sessionId;
    setResolvedSessionId(sessionId);
  }, []);

  // Función para obtener endpoint del orquestador
  const getOrchestratorEndpoint = useCallback((): string => {
    const clientBase = computeClientBaseUrl().replace(/\/$/, '');
    const apiBase = `${clientBase}/v1`;
    console.log(`📍 Generating orchestrator endpoint:`, {
      baseUrl: apiBase,
      sessionId: params.sessionId
    });

    const activeSessionId = sessionIdRef.current ?? params.sessionId;
    if (!activeSessionId) {
      console.warn('❌ sessionId is required for orchestrator');
      return '';
    }

    const orchestratorUrl = `${finalConfig.baseUrl}/v1/orchestrator/stream?session_id=${activeSessionId}`;
    console.log(`🎭 Orchestrator endpoint:`, orchestratorUrl);
    return orchestratorUrl;
  }, [computeClientBaseUrl, finalConfig.baseUrl, params.sessionId]);

  // ============================================================================
  // 🔒 TYPING LOCK: Funciones helper para activar/desactivar lock
  // ============================================================================
  /**
   * Activa el typing lock para un agente
   * Esto protege el estado typing de ser sobrescrito por eventos intermedios
   * El typing solo se desactiva al recibir un mensaje real del agente
   */
  const activateTypingLock = useCallback((agent: AgentType) => {
    // Activar lock en el store global
    typingStore.setTypingLock(agent, true);
    typingStore.setTyping(agent, true);
    logTypingPipeline(agent, 'unknown', 'typing', 'lock-activate', 'user-sent-message');
  }, [logTypingPipeline]);

  /**
   * Desactiva el typing lock para un agente
   * Se llama cuando llega el mensaje real del agente
   */
  const deactivateTypingLock = useCallback((agent: AgentType) => {
    typingStore.setTypingLock(agent, false);
    typingStore.setTyping(agent, false);
    logTypingPipeline(agent, 'typing', 'connected', 'lock-deactivate', 'message-received');
  }, [logTypingPipeline]);

  // Función para mapear evento a estado de UI
  const getStatusFromEvent = useCallback((event: string): AgentStatusType => {
    return EVENT_TO_STATUS_MAP[event] || 'connected';
  }, []);

  const getDeveloperPhaseFromEvent = useCallback((event?: string): string | undefined => {
    if (!event) {
      return undefined;
    }
    if (event.match(/developer\.(qdrant|jira|confluence|minio)_/)) {
      return 'retrieval';
    }
    const match = event.match(/developer\.(retrieval|composer|coder|validator|finalizer)\b/);
    return match?.[1];
  }, []);

  const isDeveloperPhaseCompletion = useCallback((event?: string, phase?: string): boolean => {
    if (!event || !phase) {
      return false;
    }
    if (event === `developer.${phase}_completed`) {
      return true;
    }
    if (phase === 'validator') {
      return (
        event === 'developer.validator_passed' ||
        event === 'developer.validator_max_recovery_reached'
      );
    }
    if (phase === 'finalizer') {
      return event === 'developer.finalizer_completed';
    }
    return false;
  }, []);

  const buildDeveloperProgress = useCallback((previous: DeveloperProgressInfo | undefined, event?: string, eventData?: any): DeveloperProgressInfo | undefined => {
    if (!eventData || !event) {
      return previous;
    }

    const phase = getDeveloperPhaseFromEvent(event);
    const phasesSeen = previous?.phasesSeen ?? [];
    const phasesCompleted = previous?.phasesCompleted ?? [];
    const nextPhasesSeen = phase && !phasesSeen.includes(phase) ? [...phasesSeen, phase] : phasesSeen;
    const nextPhasesCompleted =
      phase && isDeveloperPhaseCompletion(event, phase) && !phasesCompleted.includes(phase)
        ? [...phasesCompleted, phase]
        : phasesCompleted;

    const rawItemNumber = eventData.item_number;
    const hasRange = typeof rawItemNumber === 'string' && rawItemNumber.includes('-');
    let itemNumber = typeof rawItemNumber === 'number' ? rawItemNumber : undefined;
    if (itemNumber === undefined && typeof rawItemNumber === 'string' && !hasRange) {
      const match = rawItemNumber.match(/^\s*(\d+)\s*$/);
      if (match) {
        itemNumber = Number(match[1]);
      }
    }
    if (!hasRange && itemNumber === undefined && typeof eventData.item_index === 'number') {
      itemNumber = eventData.item_index + 1;
    }
    const totalItems = typeof eventData.total_items === 'number' ? eventData.total_items : undefined;
    const itemTitle = typeof eventData.item_title === 'string' ? eventData.item_title : undefined;

    return {
      ...previous,
      currentItem: itemNumber ?? previous?.currentItem,
      totalItems: totalItems ?? previous?.totalItems,
      currentItemTitle: itemTitle ?? previous?.currentItemTitle,
      currentPhase: phase ?? previous?.currentPhase,
      phasesSeen: nextPhasesSeen,
      phasesCompleted: nextPhasesCompleted,
    };
  }, [getDeveloperPhaseFromEvent, isDeveloperPhaseCompletion]);

  // Función para calcular progreso basado en eventos del developer
  const getDeveloperProgress = useCallback((event: string, eventData?: any): number | undefined => {
    const progressMap: Record<string, number> = {
      'developer.retrieval_started': 10,
      'developer.qdrant_retrieved': 20,
      'developer.jira_retrieved': 25,
      'developer.confluence_retrieved': 30,
      'developer.retrieval_completed': 33,
      'developer.composer_started': 34,
      'developer.composer_completed': 35,
      'developer.coder_started': 35,
      'developer.coder_item_started': 50, // Progreso dinámico
      'developer.coder_item_completed': 50, // Progreso dinámico
      'developer.coder_command': 50,
      'developer.coder_completed': 66,
      'developer.finalizer_vcs_skipped': 80,
      'developer.finalizer_completed': 100,
      'developer.workspace_update': 100,
    };

    // Calcular progreso dinámico para items del coder
    if (event === 'developer.coder_item_started' || event === 'developer.coder_item_completed') {
      const itemIndex = eventData?.item_index ?? eventData?.next_index ?? 0;
      const totalItems = eventData?.total_items ?? 1;
      // Progreso del coder va de 35% a 66%, distribuido entre los items
      const coderProgressRange = 66 - 35;
      const itemProgress = (itemIndex / totalItems) * coderProgressRange;
      return Math.min(66, Math.max(35, 35 + itemProgress));
    }

    return progressMap[event];
  }, []);

  // Función para detectar si un evento es de error
  const isDeveloperErrorEvent = useCallback((event: string): boolean => {
    return event.includes('_error') || 
           event.includes('_failed') || 
           event === 'developer.workspace_upload_failed';
  }, []);

  // Función para actualizar estado de agente
  const updateAgentStatus = useCallback((agent: AgentType, status: AgentStatusType, error?: string, currentEvent?: string, progress?: number, eventData?: any) => {
    setAgentStatus(prev => {
      const currentAgentStatus = prev[agent];

      // Calcular progreso si no se proporciona explícitamente
      let calculatedProgress = progress;
      if (calculatedProgress === undefined && currentEvent && agent === 'developer') {
        calculatedProgress = getDeveloperProgress(currentEvent, eventData);
      }

      // Procesar información de progreso detallado para developer
      const developerProgress =
        agent === 'developer' ? buildDeveloperProgress(currentAgentStatus?.developerProgress, currentEvent, eventData) : currentAgentStatus?.developerProgress;

      if (currentAgentStatus &&
          currentAgentStatus.status === status &&
          (currentAgentStatus.error ?? undefined) === (error ?? undefined) &&
          (currentAgentStatus.currentEvent ?? undefined) === (currentEvent ?? undefined) &&
          (currentAgentStatus.progress ?? undefined) === (calculatedProgress ?? undefined)) {
        return prev;
      }

      return {
        ...prev,
        [agent]: {
          agent,
          status,
          lastSeen: new Date(),
          error,
          currentEvent,
          progress: calculatedProgress,
          developerProgress,
          // 🔥 Preservar la bandera isSpinnerDiagrams si existe
          isSpinnerDiagrams: currentAgentStatus?.isSpinnerDiagrams,
        },
      };
    });
  }, [buildDeveloperProgress, getDeveloperProgress, isDeveloperErrorEvent]);

  // Función helper para obtener el estado actual de un agente
  const getAgentStatus = useCallback((agent: AgentType): AgentStatusType | undefined => {
    return agentStatus[agent]?.status;
  }, [agentStatus]);

  // Función para agregar mensaje
  const addMessage = useCallback((message: AgentMessage) => {
    setMessages(prev => ({
      ...prev,
      [message.agent]: [...prev[message.agent], message],
    }));
  }, []);

  // Función para actualizar feedback visual
  const updateVisualFeedback = useCallback((agent: AgentType, feedback: VisualFeedback | null) => {
    setVisualFeedback(prev => ({
      ...prev,
      [agent]: feedback
    }));
  }, []);

  // Función legacy removida - Ya no es necesaria con el servicio mock
  // Los auto-mensajes del architect ahora se manejan en mockOrchestrator.getResponse()
  const sendArchitectAutoMessages = useCallback(() => {
    console.log('⚠️ sendArchitectAutoMessages is deprecated - use mockOrchestrator instead');
  }, []);

  // 🔥 Inicializar bandera global para controlar si los diagramas siguen en generación
  useEffect(() => {
    if (typeof window !== 'undefined') {
      const existingValue = (window as any).__architectGeneratingDiagrams;
      if (typeof existingValue === 'undefined') {
        (window as any).__architectGeneratingDiagrams = false;
        console.log('🔧 [Frontend] ✅ BANDERA INITIALIZED | __architectGeneratingDiagrams=false | timestamp=%s', new Date().toISOString());
      } else {
        console.log('🔧 [Frontend] Bandera already exists | __architectGeneratingDiagrams=%s | timestamp=%s', existingValue, new Date().toISOString());
      }
    } else {
      console.warn('⚠️ [Frontend] Cannot initialize bandera - window is undefined');
    }
  }, []);

  // Función para procesar evento SSE unificado
  const processSSEEvent = useCallback((eventData: string) => {
    try {
      const parsedEvent = JSON.parse(eventData);
      
      // 🔥 DEBUG EXHAUSTIVO: Loguear TODOS los eventos architect.status
      if (parsedEvent.agent === 'architect' && parsedEvent.event === 'architect.status') {
        console.log('🔥🔥🔥 [Frontend] ARCHITECT STATUS EVENT RECEIVED:', {
          event: parsedEvent.event,
          agent: parsedEvent.agent,
          status: parsedEvent.data?.status,
          is_spinner_diagrams: parsedEvent.data?.is_spinner_diagrams,
          full_data: parsedEvent.data,
          full_event: parsedEvent,
        });
      }
      
      // 🔥 CRÍTICO: Procesar backlog PRIMERO, antes de cualquier bloqueo de typing
      // El backlog DEBE procesarse siempre, incluso si hay typing activo
      const handleIncomingBacklog = (payload?: { backlog?: any }) => {
        if (!payload || typeof payload.backlog === 'undefined') {
          return;
        }

        if (payload.backlog === null) {
          setBacklog(null);
          console.log('📋 Backlog cleared from payload');
          return;
        }

        const normalizedBacklog = normalizeBacklogPayload(payload.backlog);
        if (!normalizedBacklog) {
          console.warn('⚠️ Ignoring backlog update with invalid shape');
          return;
        }

        setBacklog(normalizedBacklog);
        persistBacklog(normalizedBacklog); // 🔥 Persistir en localStorage
        console.log(
          `📋 Backlog stored: ${normalizedBacklog.epics?.length ?? 0} epics, ${normalizedBacklog.stories?.length ?? 0} stories`
        );
      };

      // 🔥 Detectar eventos de backlog directamente (diferentes sufijos del backend)
      // ESTO DEBE PROCESARSE SIEMPRE, incluso con typing activo
      if (parsedEvent.event?.includes('backlog_update') || parsedEvent.event?.includes('backlog_updated')) {
        console.log('📋 Received backlog update event');
        handleIncomingBacklog(parsedEvent.data);
        // NO hacer return aquí - continuar procesando el evento por si tiene otros datos
      }
      
      // Verificar si el evento tiene datos de backlog en el payload
      if (parsedEvent.data?.backlog) {
        console.log('📋 Backlog detected in event payload');
        handleIncomingBacklog(parsedEvent.data);
        // NO hacer return - continuar procesando
      }

      // Manejar eventos del sistema (connected, heartbeat, etc.)
      // 🔒 REGLA CRÍTICA: Solo ignorar actualizaciones de STATUS, NO bloquear todo el evento
      if (parsedEvent.event === 'connected' || parsedEvent.event === 'heartbeat') {
        // Verificar si hay algún agente en estado typing con lock activo (usar store)
        const typingAgent = (['pm', 'architect', 'developer'] as AgentType[]).find(agent => {
          return typingStore.getTyping(agent) && typingStore.getTypingLock(agent);
        });
        
        if (typingAgent) {
          logTypingPipeline(typingAgent, 'typing', parsedEvent.event, 'reject', 'typing-active-ignore-heartbeat');
          console.log(`⏸️ Ignorando actualización de status de ${parsedEvent.event} - hay agente en typing (${typingAgent})`);
          // NO hacer return - el evento puede tener otros datos (backlog, etc.) que ya procesamos arriba
          // Solo no procesar la actualización de status
        } else {
          console.log(`🔔 System event:`, parsedEvent.event);
        }
        // NO hacer return aquí - permitir que el evento continúe si tiene más datos
      }
      
      // 🔥 Detectar eventos de diagrama funcional del owner
      if (parsedEvent.event === 'owner.diagram_ready') {
        console.log('📊 Received owner.diagram_ready event');
        
        if (parsedEvent.data?.diagrams) {
          const diagrams = parsedEvent.data.diagrams;
          // Mapear el diagrama funcional del backend al formato esperado por el frontend
          const mappedDiagram = {
            functional: diagrams.functional,
            metadata: diagrams.metadata || {},
          };
          setOwnerDiagram(mappedDiagram);
          persistOwnerDiagram(mappedDiagram); // 🔥 Persistir en localStorage
          console.log('📊 Owner functional diagram stored');
        }
        return;
      }
      
      // 🔥 Detectar eventos de diagramas del architect
      if (parsedEvent.event === 'architect.diagrams_ready') {
        console.log('📊 Received architect.diagrams_ready event');
        
        // 🔥 NO desactivar inmediatamente - se desactivará después del delay
        console.log('⏳ [Frontend] Diagrams ready event received - keeping spinner visible for 1.5s delay | timestamp=%s',
          new Date().toISOString()
        );
        
        if (parsedEvent.data?.diagrams) {
          const diagrams = parsedEvent.data.diagrams;
          // Mapear los diagramas del backend al formato esperado por el frontend
          const mappedDiagrams = {
            architecture: diagrams.diagram_architecture || diagrams.architecture,
            database: diagrams.diagram_database || diagrams.database,
            sequence: diagrams.diagram_sequence || diagrams.sequence,
            components: diagrams.diagram_components || diagrams.components,
            metadata: diagrams.metadata || {},
          };
          setArchitectDiagrams(mappedDiagrams);
          persistDiagrams(mappedDiagrams); // 🔥 Persistir en localStorage
          console.log('📊 Architect diagrams stored:', Object.keys(mappedDiagrams).filter(k => k !== 'metadata' && mappedDiagrams[k as keyof typeof mappedDiagrams]));
        }
        
        // 🔥 Si el spinner está activo cuando se reciben los diagramas, ocultarlo después de un delay
        // Esto permite que el overlay tenga tiempo de renderizarse y mostrarse al usuario
        setAgentStatus(prev => {
          const currentSpinnerActive = prev.architect?.isSpinnerDiagrams === true;
          if (currentSpinnerActive) {
            console.log('✅ [Frontend] Diagrams ready received - will hide spinner after 1.5s delay | agent=architect');
            // Agregar delay de 1.5 segundos para que el overlay se muestre
            setTimeout(() => {
              // 🔥 Ahora desactivar tanto la bandera como el spinner
              if (typeof window !== 'undefined') {
                const previousBanderaState = (window as any).__architectGeneratingDiagrams;
                (window as any).__architectGeneratingDiagrams = false;
                console.log('🔄 [Frontend] BANDERA DEACTIVATED after delay | previous=%s | current=false | timestamp=%s',
                  previousBanderaState,
                  new Date().toISOString()
                );
              }
              
              setAgentStatus(prev => ({
                ...prev,
                architect: {
                  ...prev.architect,
                  agent: 'architect',
                  isSpinnerDiagrams: false,
                  lastSeen: new Date(),
                },
              }));
              console.log('✅ [Frontend] Spinner hidden after delay');
            }, 1500);
            
            return prev; // No cambiar el estado aún
          }
          
          return {
            ...prev,
            architect: {
              ...prev.architect,
              agent: 'architect',
              isSpinnerDiagrams: false,
              lastSeen: new Date(),
            },
          };
        });
        return;
      }
      
      // Verificar que sea un evento de agente con estructura completa
      if (!parsedEvent.agent || !parsedEvent.data) {
        console.warn(`⚠️ Event without agent or data structure, ignoring:`, parsedEvent);
        return;
      }
      
      const ssePayload: SSEPayload = parsedEvent;
      const { agent, event, data } = ssePayload;

      console.log(`📨 Event from ${agent}:`, event, {
        targetArea: data.targetArea,
        type: data.type,
        data
      });

      // 🔥 REGLA MÁS IMPORTANTE: Ignorar cualquier evento que intente desactivar el spinner mientras los diagramas siguen generándose
      const currentBanderaState = typeof window !== 'undefined' ? (window as any).__architectGeneratingDiagrams : undefined;
      const isTryingToDeactivate = agent === 'architect' && event === 'architect.status' && data.is_spinner_diagrams === false;
      
      console.log('🔍 [Frontend] Protection check | agent=%s | event=%s | is_spinner_diagrams=%s | __architectGeneratingDiagrams=%s | isTryingToDeactivate=%s', 
        agent, 
        event, 
        data.is_spinner_diagrams, 
        currentBanderaState, 
        isTryingToDeactivate
      );
      
      if (
        agent === 'architect' &&
        event === 'architect.status' &&
        data.is_spinner_diagrams === false &&
        typeof window !== 'undefined' &&
        (window as any).__architectGeneratingDiagrams === true
      ) {
        console.log('⏸️ [Frontend] ✅✅✅ PROTECTION TRIGGERED - Ignorando intento de apagar spinner (diagramas aún en progreso) | agent=architect | event=architect.status | is_spinner_diagrams=false | __architectGeneratingDiagrams=true');
        return;
      } else if (isTryingToDeactivate && currentBanderaState !== true) {
        console.log('⚠️ [Frontend] Evento intenta desactivar spinner pero bandera NO está activa | agent=%s | event=%s | __architectGeneratingDiagrams=%s | Se procesará normalmente', 
          agent, 
          event, 
          currentBanderaState
        );
      }

      // 🔥 DEBUG: Log completo del payload para verificar qué está llegando
      console.log(`🔍 [Frontend] DEBUG - Full payload inspection:`, {
        agent,
        event,
        dataKeys: Object.keys(data),
        dataValues: Object.entries(data).map(([key, value]) => ({ key, value, type: typeof value })),
        hasIsSpinnerDiagrams: 'is_spinner_diagrams' in data,
        isSpinnerDiagramsValue: data.is_spinner_diagrams,
        isSpinnerDiagramsType: typeof data.is_spinner_diagrams,
        fullData: JSON.stringify(data, null, 2),
        __architectGeneratingDiagrams: typeof window !== 'undefined' ? (window as any).__architectGeneratingDiagrams : 'N/A'
      });

      // 🔥 DETECCIÓN DE BANDERA is_spinner_diagrams: Verificar PRIMERO si viene la bandera
      // Esto debe hacerse ANTES de cualquier otra lógica de status
      const hasSpinnerFlag = data.is_spinner_diagrams !== undefined;
      const incomingSpinnerState = data.is_spinner_diagrams === true;
      const currentSpinnerState = agentStatus[agent]?.isSpinnerDiagrams === true;
      
      // 🔥 DEBUG: Verificar condiciones para activar la bandera
      if (agent === 'architect' && hasSpinnerFlag) {
        console.log('🔍 [Frontend] DEBUG - Condiciones para activar bandera:', {
          agent,
          event,
          incomingSpinnerState,
          isArchitectStatus: event === 'architect.status',
          shouldActivate: agent === 'architect' && event === 'architect.status' && incomingSpinnerState,
          currentBandera: typeof window !== 'undefined' ? (window as any).__architectGeneratingDiagrams : 'N/A'
        });
      }
      
      // 🔥 Cuando llegue un evento architect.status con is_spinner_diagrams=true, activar la bandera global
      const shouldActivateBandera = agent === 'architect' && event === 'architect.status' && incomingSpinnerState;
      console.log('🔍 [Frontend] Bandera activation check | agent=%s | event=%s | incomingSpinnerState=%s | shouldActivateBandera=%s | currentBandera=%s',
        agent,
        event,
        incomingSpinnerState,
        shouldActivateBandera,
        typeof window !== 'undefined' ? (window as any).__architectGeneratingDiagrams : 'N/A'
      );
      
      if (shouldActivateBandera) {
        if (typeof window !== 'undefined') {
          const previousBanderaState = (window as any).__architectGeneratingDiagrams;
          (window as any).__architectGeneratingDiagrams = true;
          console.log('🔥🔥🔥 [Frontend] ✅✅✅ BANDERA ACTIVATED - is_spinner_diagrams=true detected - setting __architectGeneratingDiagrams=true | agent=architect | previous=%s | current=true',
            previousBanderaState
          );
          
          // 🔥 DESACTIVAR TYPING INDICATOR cuando el spinner se activa
          console.log('🔥 [Frontend] Deactivating typing indicator for architect since spinner is now active');
          typingStore.setTyping('architect', false);
          typingStore.setTypingLock('architect', false);
        } else {
          console.warn('⚠️ [Frontend] Cannot activate bandera - window is undefined');
        }
      }
      
      if (hasSpinnerFlag) {
        console.log(`🔍 [Frontend] is_spinner_diagrams detected in payload:`, {
          agent,
          is_spinner_diagrams: data.is_spinner_diagrams,
          dataKeys: Object.keys(data),
          fullData: data,
          currentSpinnerState,
          incomingSpinnerState
        });
        
        // Actualizar la bandera en el estado, preservando el status actual si hay spinner activo
        console.log('🔍 [Frontend] Updating agent status with spinner flag | agent=%s | incomingSpinnerState=%s | currentSpinnerState=%s | hasSpinnerFlag=%s',
          agent,
          incomingSpinnerState,
          currentSpinnerState,
          hasSpinnerFlag
        );
        
        setAgentStatus(prev => {
          const currentStatus = prev[agent]?.status || 'connected';
          const previousSpinnerState = prev[agent]?.isSpinnerDiagrams;
          // Si el spinner se activa, mantener el status actual (no cambiar a connected)
          // Si el spinner se desactiva, permitir cambiar a connected
          const newStatus = incomingSpinnerState ? currentStatus : (data.status || currentStatus);
          
          console.log('🔍 [Frontend] setAgentStatus callback | agent=%s | previousSpinnerState=%s | incomingSpinnerState=%s | newStatus=%s | currentStatus=%s',
            agent,
            previousSpinnerState,
            incomingSpinnerState,
            newStatus,
            currentStatus
          );
          
          const newState = {
            ...prev,
            [agent]: {
              ...prev[agent],
              agent,
              status: newStatus,
              isSpinnerDiagrams: incomingSpinnerState,
              lastSeen: new Date(),
            },
          };
          
          console.log('✅ [Frontend] Agent status updated | agent=%s | isSpinnerDiagrams=%s | status=%s | newState=%s',
            agent,
            newState[agent]?.isSpinnerDiagrams,
            newState[agent]?.status,
            JSON.stringify(newState[agent], null, 2)
          );
          
          return newState;
        });
        
        if (incomingSpinnerState) {
          console.log(`🔥🔥🔥 [Frontend] ✅✅✅ is_spinner_diagrams=true detected - activating spinner! | agent=${agent} | timestamp=${new Date().toISOString()}`);
        } else {
          const banderaState = typeof window !== 'undefined' ? (window as any).__architectGeneratingDiagrams : 'N/A';
          console.log(`✅ [Frontend] is_spinner_diagrams=false detected - hiding spinner | agent=${agent} | __architectGeneratingDiagrams=${banderaState} | timestamp=${new Date().toISOString()}`);
          if (banderaState === true && agent === 'architect') {
            console.warn(`⚠️ [Frontend] WARNING: Spinner being hidden but bandera is still true! This should have been blocked by protection! | agent=${agent}`);
          }
        }
        
        // Si hay spinner activo, NO continuar con la actualización de status normal
        // El estado ya fue actualizado arriba
        if (incomingSpinnerState) {
          // Continuar procesando el evento normalmente pero sin actualizar status
          // (ya se actualizó arriba preservando el status actual)
        }
      }

      // Actualizar estado basado en el evento
      // 🔥 IMPORTANTE: Solo actualizar status si NO hay spinner activo o si el spinner se desactivó
      const shouldPreserveSpinner = currentSpinnerState || incomingSpinnerState;
      
      // 🔒 REGLA CRÍTICA: Si el agente está en estado typing, IGNORAR TODOS los eventos de status
      // Esto incluye: orchestrator.heartbeat, orchestrator.status, alive, connected, processing, etc.
      const currentStatus = agentStatus[agent]?.status;
      const isTyping = typingStore.getTyping(agent); // Usar store en lugar de estado React
      const isLocked = typingStore.getTypingLock(agent); // Usar store en lugar de ref
      
      // Si es un evento de status, usar el status directamente del data
      if (data.type === 'status' && data.targetArea === 'status' && data.status) {
        // 🔒 BLOQUEO ABSOLUTO: Si el agente está en typing, ignorar TODOS los eventos de status
        if (isTyping && isLocked) {
          logTypingPipeline(agent, 'typing', data.status, 'reject', 'typing-active-ignore-status');
          // NO actualizar el status, mantener typing hasta que llegue mensaje real
          // Continuar procesando el resto del evento (puede haber otros datos útiles)
        } else if (hasSpinnerFlag && incomingSpinnerState) {
          logTypingPipeline(agent, 'unknown', data.status, 'skip', 'spinner-active');
          // Ya se actualizó el estado arriba preservando el status actual
        } else {
          const statusValue = data.status as AgentStatusType;
          
          // 🔥 CORRECCIÓN MEJORADA: Usar setAgentStatus con función updater + state machine + typing lock
          setAgentStatus(prev => {
            const prevStatus = prev[agent]?.status;
            
            // 🔒 FILTRO DE DUPLICADOS: Si el estado no cambia, no actualizar
            if (prevStatus === statusValue) {
              logTypingPipeline(agent, prevStatus, statusValue, 'skip', 'duplicate-status');
              return prev;
            }
            
            // 🔒 TYPING LOCK: Si hay lock activo y el estado actual es typing, preservar typing
            // NUNCA permitir que eventos de status cambien typing
            const currentLockState = typingStore.getTypingLock(agent);
            const currentTypingState = typingStore.getTyping(agent);
            if (currentLockState && currentTypingState) {
              logTypingPipeline(agent, prevStatus, statusValue, 'preserve', 'typing-lock-active');
              return prev; // No actualizar el status, mantener typing
            }
            
            // 🔒 STATE MACHINE: Verificar si la transición es válida
            if (!isValidStateTransition(prevStatus, statusValue)) {
              logTypingPipeline(agent, prevStatus, statusValue, 'reject', 'invalid-transition');
              return prev; // Rechazar transición inválida
            }
            
            // Si hay spinner activo, mantener el status actual en lugar de cambiarlo
            if (shouldPreserveSpinner && statusValue === 'connected') {
              logTypingPipeline(agent, prevStatus, statusValue, 'preserve', 'spinner-active');
              return prev; // No actualizar el status, solo preservar el estado actual
            }
            
            // ✅ Transición válida: actualizar el status
            logTypingPipeline(agent, prevStatus, statusValue, 'update', 'valid-transition');
            const currentAgentStatus = prev[agent];
            // Calcular progreso para eventos del developer
            const eventProgress = agent === 'developer' ? getDeveloperProgress(event, data) : undefined;
            // Detectar si es un evento de error
            const isError = agent === 'developer' && isDeveloperErrorEvent(event);
            const errorMessage: string | undefined = isError
              ? (typeof data.error === 'string' ? data.error :
                 typeof data.message === 'string' ? data.message :
                 `Error en ${event}`)
              : undefined;

            // Procesar información de progreso detallado para developer
            const developerProgress =
              agent === 'developer'
                ? buildDeveloperProgress(currentAgentStatus?.developerProgress, event, data)
                : currentAgentStatus?.developerProgress;

            return {
              ...prev,
              [agent]: {
                ...currentAgentStatus,
                agent,
                status: isError ? 'error' : statusValue,
                lastSeen: new Date(),
                currentEvent: event,
                progress: eventProgress ?? currentAgentStatus?.progress,
                error: errorMessage ?? currentAgentStatus?.error,
                developerProgress,
                // Preservar isSpinnerDiagrams si existe
                isSpinnerDiagrams: currentAgentStatus?.isSpinnerDiagrams,
              },
            };
          });
        }
      } else {
        // Para otros eventos, usar el mapeo de eventos
        const newStatus = getStatusFromEvent(event);
        
        // 🔒 BLOQUEO ABSOLUTO: Si el agente está en typing, ignorar TODOS los eventos de status
        if (isTyping && isLocked && (data.type === 'status' || newStatus !== 'typing')) {
          logTypingPipeline(agent, 'typing', newStatus, 'reject', 'typing-active-ignore-status');
          console.log(`⏸️ Ignorando evento de status para ${agent} - manteniendo typing hasta mensaje real | event=${event}`);
          // NO actualizar el status
        } else if (data.type === 'status' && newStatus !== 'typing' && data.targetArea === 'status') {
          // Solo actualizar si no es un evento de status que cambiaría typing a connected
          // Los eventos de status pueden venir antes del mensaje real
          console.log(`⏸️ Ignorando evento de status para ${agent} - manteniendo typing hasta mensaje real`);
        } else {
          // 🔥 Si hay spinner activo y el nuevo status es 'connected', no actualizar
          if (shouldPreserveSpinner && newStatus === 'connected') {
            console.log(`⏸️ Preservando estado actual - spinner activo, no cambiar a connected | agent=${agent} | event=${event}`);
            // No actualizar el status, solo preservar el estado actual
          } else {
            // Detectar si es un evento de error del developer
            const isError = agent === 'developer' && isDeveloperErrorEvent(event);
            const errorMessage: string | undefined = isError
              ? (typeof data.error === 'string' ? data.error :
                 typeof data.message === 'string' ? data.message :
                 `Error en ${event}`)
              : undefined;
            updateAgentStatus(agent, isError ? 'error' : newStatus, errorMessage, event, undefined, data);
          }
        }
      }

      // 🔥 CRÍTICO: Procesar backlog ANTES del switch, para asegurar que siempre se procese
      // incluso si hay typing activo o bloqueos de status
      if (data.type === 'backlog_update' && data.backlog) {
        console.log('📋 Backlog detected in switch area - processing immediately');
        handleIncomingBacklog({ backlog: data.backlog });
        // NO hacer return - continuar procesando el resto del evento
      }

      // Procesar según targetArea
      switch (data.targetArea) {
        case 'chat':
          // Mensajes para el área de chat
          if (data.type === 'message' && data.content) {
            const message: AgentMessage = {
              id: Date.now().toString(),
              agent,
              event,
              content: data.content,
              timestamp: new Date(),
              data: {
                ...data,
                isUser: data.isUser ?? false,  // 🔥 Asegurar que isUser esté definido
              },
              targetArea: 'chat',
            };
            addMessage(message);
            
            // 🔥 Ocultar indicador de typing cuando llega la respuesta del agente
            // PERO NO sobrescribir si estamos generando diagramas (isSpinnerDiagrams = true)
            if (!data.isUser) {
              // Usar función de actualización que lee el estado actual
              setAgentStatus(prev => {
                const currentStatus = prev[agent]?.status;
                const isLocked = typingStore.getTypingLock(agent); // Usar store
                const isTypingFromStore = typingStore.getTyping(agent); // Usar store
                // Verificar tanto el estado actual como el payload entrante
                const currentSpinnerActive = prev[agent]?.isSpinnerDiagrams === true;
                const incomingSpinnerActive = data.is_spinner_diagrams === true;
                const isSpinnerActive = currentSpinnerActive || incomingSpinnerActive;
                
                // 🔥 SOLO ocultar typing si el store indica que está activo
                // Si ya cambió a processing/connected por un evento de status anterior, no hacer nada
                if (!isSpinnerActive && isTypingFromStore) {
                  // 🔒 Desactivar typing lock cuando llega el mensaje real
                  deactivateTypingLock(agent);
                  logTypingPipeline(agent, currentStatus, 'connected', 'hide-typing', 'message-received');
                  return {
                    ...prev,
                    [agent]: {
                      ...prev[agent],
                      agent,
                      status: 'connected',
                      lastSeen: new Date(),
                      // Preservar isSpinnerDiagrams si existe
                      isSpinnerDiagrams: prev[agent]?.isSpinnerDiagrams,
                    },
                  };
                } else if (!isTypingFromStore) {
                  // El estado ya cambió (probablemente por un evento de status anterior)
                  // Si había lock activo, desactivarlo de todas formas
                  if (isLocked) {
                    deactivateTypingLock(agent);
                  }
                  logTypingPipeline(agent, currentStatus, 'connected', 'skip', 'status-already-changed');
                  return prev; // No cambiar el estado
                } else {
                  // Spinner activo, mantener estado actual
                  logTypingPipeline(agent, currentStatus, 'connected', 'preserve', 'spinner-active');
                  // Asegurar que isSpinnerDiagrams esté activo si viene en el payload
                  if (incomingSpinnerActive && !currentSpinnerActive) {
                    return {
                      ...prev,
                      [agent]: {
                        ...prev[agent],
                        agent,
                        isSpinnerDiagrams: true,
                        lastSeen: new Date(),
                      },
                    };
                  }
                  return prev; // No cambiar el estado si el spinner está activo
                }
              });
            }
            
            // 🔥 Detectar banderas de switch automático
            // En lugar de hacer switch inmediato, solicitar transición con modal
            if (data.shouldSwitchToArchitect) {
              console.log('🎯 Transition requested: PMO -> Architect');
              if (onAgentTransitionRequestRef.current) {
                onAgentTransitionRequestRef.current('pm', 'architect');
              } else if (onAgentSwitchRef.current) {
                // Fallback: si no hay callback de transición, hacer switch directo
                console.log('⚠️ No transition callback, switching directly');
                onAgentSwitchRef.current('architect');
              }
            } else if (data.shouldSwitchToDeveloper) {
              console.log('🎯 Transition requested: Architect -> Developer');
              if (onAgentTransitionRequestRef.current) {
                onAgentTransitionRequestRef.current('architect', 'developer');
              } else if (onAgentSwitchRef.current) {
                // Fallback: si no hay callback de transición, hacer switch directo
                console.log('⚠️ No transition callback, switching directly');
                onAgentSwitchRef.current('developer');
              }
            }
          }
          break;
          
        case 'visual':
          if (data.type === 'workspace_update') {
            console.log('🛠️ Received developer workspace update', {
              snapshot: data.workspace_snapshot,
              upload: data.workspace_upload,
              github: data.github,
            });
            
            // Extraer información de GitHub del evento si está disponible
            const githubData = data.github as Record<string, unknown> | null | undefined;
            const githubInfo = githubData && typeof githubData === 'object' ? {
              repository: githubData.repository as string | undefined,
              branch: githubData.branch as string | undefined,
              branch_url: githubData.branch_url as string | undefined,
              commit_sha: githubData.commit_sha as string | undefined,
              pr_url: githubData.pr_url as string | undefined,
              pr_number: githubData.pr_number as number | undefined,
              files_count: githubData.files_count as number | undefined,
            } : null;
            
            const workspacePayload: DeveloperWorkspaceData = {
              snapshot: (data.workspace_snapshot as DeveloperWorkspaceData['snapshot']) ?? null,
              upload: (data.workspace_upload as DeveloperWorkspaceData['upload']) ?? null,
              filesChanged: (data.files_changed as string[]) ?? [],
              diffPatch: (data.diff_patch as string) ?? null,
              github: githubInfo, // Incluir información de GitHub directamente del evento
            };
            setDeveloperWorkspace(workspacePayload);
            persistDeveloperWorkspace(workspacePayload); // 💾 Persistir en localStorage
            updateAgentStatus('developer', 'connected', undefined, 'developer.workspace_update', 100);
            break;
          }
          
          // Procesar evento finalizer_completed para actualizar info de GitHub
          // Este evento puede llegar después de workspace_update, así que actualizamos si hay info nueva
          if (event === 'developer.finalizer_completed' && agent === 'developer') {
            console.log('✅ Received finalizer_completed with GitHub info', { event, data, fullPayload: parsedEvent });
            
            // Los datos de GitHub pueden venir directamente en data o en el payload del evento
            const eventData = parsedEvent.data || data;
            const githubInfo = {
              repository: (eventData.repository || data.repository) as string | undefined,
              branch: (eventData.branch || data.branch) as string | undefined,
              branch_url: (eventData.branch_url || data.branch_url) as string | undefined,
              commit_sha: (eventData.commit_sha || data.commit_sha) as string | undefined,
              pr_url: (eventData.pr_url || data.pr_url) as string | undefined,
              pr_number: (eventData.pr_number || data.pr_number) as number | undefined,
              files_count: (eventData.files_count || data.files_count) as number | undefined,
            };
            
            console.log('📦 Extracted GitHub info from finalizer_completed:', githubInfo);
            
            // Actualizar workspace con info de GitHub (solo si hay información nueva)
            const hasGithubInfo = Object.values(githubInfo).some(val => val !== undefined);
            if (hasGithubInfo) {
              setDeveloperWorkspace(prev => {
                // Si prev es null, crear un objeto nuevo con la estructura correcta
                if (!prev) {
                  return {
                    snapshot: null,
                    upload: null,
                    filesChanged: [],
                    diffPatch: null,
                    github: githubInfo,
                  };
                }
                
                // Si prev existe, actualizar solo el campo github (merge con info existente)
                const updated: DeveloperWorkspaceData = {
                  snapshot: prev.snapshot ?? null,
                  upload: prev.upload ?? null,
                  filesChanged: prev.filesChanged ?? [],
                  diffPatch: prev.diffPatch ?? null,
                  github: { ...prev.github, ...githubInfo }, // Merge para preservar info existente
                };
                
                console.log('🔄 Updated developerWorkspace with GitHub info from finalizer:', updated);
                return updated;
              });
            }
            
            updateAgentStatus('developer', 'connected', undefined, 'developer.finalizer_completed', 100);
            break;
          }
          // 🔥 Eventos para el área visual (backlog updates)
          // El backlog ya se procesó arriba, pero procesar aquí también por compatibilidad
          if (data.type === 'backlog_update' && data.backlog) {
            console.log('📋 Received backlog update in visual area');
            handleIncomingBacklog({ backlog: data.backlog });
          }
          // Feedback visual para el área principal
          if (data.type === 'status' && data.title) {
            const feedback: VisualFeedback = {
              agent,
              title: data.title,
              description: data.description,
              status: 'processing' as const // Simplificado - procesando por defecto
            };
            updateVisualFeedback(agent, feedback);
          }
          break;

        case 'backlog':
          // 🔥 Backend puede mandar targetArea "backlog"
          // El backlog ya se procesó arriba, pero procesar aquí también por compatibilidad
          if (data.type === 'backlog_update' && data.backlog) {
            console.log('📋 Received backlog update in backlog area');
            handleIncomingBacklog({ backlog: data.backlog });
          }
          break;

        case 'status':
          // Estados de conexión/typing
          // 🔒 REGLA CRÍTICA: Si el agente está en typing, NO actualizar el status
          const currentAgentStatus = agentStatus[agent]?.status;
          const isAgentTyping = typingStore.getTyping(agent); // Usar store
          const isAgentLocked = typingStore.getTypingLock(agent); // Usar store
          
          if (data.status && !(isAgentTyping && isAgentLocked)) {
            updateAgentStatus(agent, data.status);
          } else if (isAgentTyping && isAgentLocked) {
            logTypingPipeline(agent, 'typing', data.status || 'unknown', 'reject', 'typing-active-ignore-status');
          }
          break;
      }

    } catch (error) {
      console.error(`Error processing SSE event:`, error);
    }
  }, [getStatusFromEvent, updateAgentStatus, addMessage, updateVisualFeedback, setBacklog, agentStatus, logTypingPipeline, deactivateTypingLock, persistBacklog, persistDiagrams]);
  
  // Actualizar referencia del callback cuando cambie
  useEffect(() => {
    onAgentSwitchRef.current = onAgentSwitch;
  }, [onAgentSwitch]);

  useEffect(() => {
    onAgentTransitionRequestRef.current = onAgentTransitionRequest;
  }, [onAgentTransitionRequest]);

  // Función para asegurar que la sesión existe en el backend
  const ensureSession = useCallback(async (): Promise<string | null> => {
    if (isMockMode) {
      const sessionId = params.sessionId ?? sessionIdRef.current ?? null;
      if (sessionId) {
        updateResolvedSession(sessionId);
      }
      return sessionId;
    }
    try {
      const sessionId = params.sessionId ?? sessionIdRef.current ?? null;
      if (!sessionId) {
        console.error('❌ No sessionId provided');
        return null;
      }

      // Verificar que el sessionId sea un UUID válido
      const isUUID = /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i.test(sessionId);
      
      if (!isUUID) {
        console.error('❌ Invalid session ID format:', sessionId);
        return null;
      }

      // Verificar si la sesión existe en el backend
      const checkUrl = `${finalConfig.baseUrl}/v1/sessions/${sessionId}`;
      console.log('🔍 Checking if session exists:', checkUrl);
      
      const checkResponse = await fetch(checkUrl);
      
      if (checkResponse.ok) {
        console.log('✅ Session already exists:', sessionId);
        updateResolvedSession(sessionId);
        return sessionId;
      } else {
        console.error('❌ Session does not exist:', sessionId);
        return null;
      }
    } catch (error) {
      console.error('❌ Error ensuring session exists:', error);
      return null;
    }
  }, [finalConfig.baseUrl, isMockMode, params.sessionId, updateResolvedSession]);

  useEffect(() => {
    if (params.sessionId && params.sessionId !== sessionIdRef.current) {
      sessionIdRef.current = params.sessionId;
      setResolvedSessionId(params.sessionId);
    }
    if (params.projectId !== projectIdRef.current) {
      projectIdRef.current = params.projectId ?? null;
    }
  }, [params.sessionId, params.projectId]);

  // Función para conectar al orquestador
  const connect = useCallback(async () => {
    if (isMockMode) {
      console.log('🧪 Mock mode enabled – skipping backend SSE connection');
      setIsConnected(true);
      ['pm', 'architect', 'developer'].forEach(agent => {
        updateAgentStatus(agent as AgentType, 'connected');
      });
      return;
    }

    // 🔥 FIX: Evitar múltiples conexiones simultáneas
    // Si ya hay una conexión activa o en progreso, no crear otra
    if (connection.current.eventSource) {
      const currentState = connection.current.eventSource.readyState;
      if (currentState === EventSource.CONNECTING || currentState === EventSource.OPEN) {
        console.log(`⏸️ Connection already in progress or open | readyState=${currentState === 0 ? 'CONNECTING' : 'OPEN'} | skipping new connection`);
        return;
      }
    }

    const attemptId = ++connectAttemptRef.current;
    console.log(`🔌 [Connect] Starting connection attempt | attemptId=${attemptId}`);

    // Asegurar que la sesión existe antes de conectar
    const sessionId = await ensureSession();
    if (!sessionId) {
      console.error('❌ Cannot connect: session not ready');
      setIsConnected(false);
      return;
    }

    // 🔥 Cargar datos persistentes al conectar
    await loadDataFromBackend(sessionId);

    // Cerrar conexión existente si existe
    if (connection.current.eventSource) {
      connection.current.eventSource.close();
    }

    // Limpiar timeout anterior
    if (reconnectTimeout.current) {
      clearTimeout(reconnectTimeout.current);
    }

    const endpoint = getOrchestratorEndpoint();
    console.log(`🔗 Attempting to connect to orchestrator:`, endpoint);

    if (!endpoint) {
      console.error(`❌ No endpoint generated for orchestrator`);
      setIsConnected(false);
      return;
    }

    console.log(`🔄 Setting orchestrator status to connecting...`);

    try {
      console.log(`🚀 Creating EventSource for orchestrator: ${endpoint}`);
      const eventSource = new EventSource(endpoint);
      if (attemptId !== connectAttemptRef.current) {
        console.log('⚠️ Stale connection attempt detected, closing unused EventSource');
        eventSource.close();
        return;
      }
      connection.current.eventSource = eventSource;

      eventSource.onopen = () => {
        if (attemptId !== connectAttemptRef.current) {
          console.log('⚠️ Stale onopen handler, ignoring');
          eventSource.close();
          return;
        }
        console.log(`🔗 ✅ Connected to orchestrator | attemptId=${attemptId} | readyState=${eventSource.readyState}`);
        setIsConnected(true);
        connection.current.reconnectAttempts = 0;
        connection.current.status = 'connected';

        // Marcar todos los agentes como conectados
        ['pm', 'architect', 'developer'].forEach(agent => {
          console.log(`✅ Setting ${agent} status to connected`);
          updateAgentStatus(agent as AgentType, 'connected');
        });
      };

      eventSource.onmessage = (event) => {
        // 🔥 DEBUG: Loguear TODOS los eventos que llegan, raw
        console.log('📡 [SSE RAW] Received event:', {
          eventData: event.data,
          dataLength: event.data?.length,
          firstChars: event.data?.substring(0, 100),
        });
        
        if (attemptId !== connectAttemptRef.current) {
          return;
        }
        try {
          processSSEEvent(event.data);
        } catch (error) {
          console.error('❌ Error processing SSE message:', error, {
            data: event.data
          });
        }
      };

      // Listen for agent_message events
      eventSource.addEventListener('agent_message', (event: MessageEvent) => {
        if (attemptId !== connectAttemptRef.current) {
          return;
        }
        try {
          const data = JSON.parse(event.data);
          console.log('📨 Received agent_message:', data);
          
          const agent = (data.agent || 'pm') as AgentType;
          const messageData = data.data || {};
          const message: AgentMessage = {
            id: Date.now().toString() + '-' + Math.random().toString(36).substr(2, 9),
            agent,
            event: 'agent.message',
            content: data.message,
            timestamp: new Date(data.timestamp * 1000),
            data: { isUser: false, ...messageData },
            targetArea: 'chat',
          };
          addMessage(message);
          
          // 🔥 Desactivar typing lock y cambiar a connected cuando llega mensaje real
          setAgentStatus(prev => {
            const currentStatus = prev[agent]?.status;
            const isLocked = typingStore.getTypingLock(agent); // Usar store
            const isTypingFromStore = typingStore.getTyping(agent); // Usar store
            
            if (isLocked && isTypingFromStore) {
              deactivateTypingLock(agent);
              logTypingPipeline(agent, 'typing', 'connected', 'hide-typing', 'agent-message-received');
              return {
                ...prev,
                [agent]: {
                  ...prev[agent],
                  agent,
                  status: 'connected',
                  lastSeen: new Date(),
                  isSpinnerDiagrams: prev[agent]?.isSpinnerDiagrams,
                },
              };
            }
            
            // Si no estaba en typing, solo actualizar lastSeen
            return {
              ...prev,
              [agent]: {
                ...prev[agent],
                agent,
                lastSeen: new Date(),
                isSpinnerDiagrams: prev[agent]?.isSpinnerDiagrams,
              },
            };
          });
          
          // 🔥 Detectar banderas de switch automático en agent_message
          if (messageData.shouldSwitchToArchitect) {
            console.log('🎯 Transition requested: PMO -> Architect (from agent_message)');
            if (onAgentTransitionRequestRef.current) {
              onAgentTransitionRequestRef.current('pm', 'architect');
            } else if (onAgentSwitchRef.current) {
              console.log('⚠️ No transition callback, switching directly');
              onAgentSwitchRef.current('architect');
            }
          } else if (messageData.shouldSwitchToDeveloper) {
            console.log('🎯 Transition requested: Architect -> Developer (from agent_message)');
            if (onAgentTransitionRequestRef.current) {
              onAgentTransitionRequestRef.current('architect', 'developer');
            } else if (onAgentSwitchRef.current) {
              console.log('⚠️ No transition callback, switching directly');
              onAgentSwitchRef.current('developer');
            }
          }
          
          // 🔥 Detectar confirmación del usuario para mostrar backlog (cuando el usuario envía mensaje)
          // Esto se manejará cuando el usuario envíe un mensaje, no aquí
        } catch (error) {
          console.error('Error processing agent_message:', error);
        }
      });
      
      // 🔥 Listen for backlog_updated events (via processSSEEvent)
      // El evento se procesará en processSSEEvent como evento normal

      // Listen for agent_change events
      eventSource.addEventListener('agent_change', (event: MessageEvent) => {
        if (attemptId !== connectAttemptRef.current) {
          return;
        }
        try {
          const data = JSON.parse(event.data);
          console.log('📨 Received agent_change:', data);
          const agent = (data.agent || 'pm') as AgentType;
          updateAgentStatus(agent, 'processing');
        } catch (error) {
          console.error('Error processing agent_change:', error);
        }
      });

      eventSource.onerror = (error) => {
        if (attemptId !== connectAttemptRef.current) {
          console.log('⚠️ Stale onerror handler, ignoring');
          eventSource.close();
          return;
        }
        const target = error.target as EventSource;
        const readyState = target?.readyState;
        const readyStateText = readyState === 0 ? 'CONNECTING' : readyState === 1 ? 'OPEN' : 'CLOSED';
        
        console.error(`❌ SSE connection error for orchestrator:`, {
          error,
          readyState,
          readyStateText,
          attempt: connection.current.reconnectAttempts,
          attemptId,
          endpoint,
          url: target?.url
        });
        
        // Solo marcar como desconectado si realmente está cerrado
        // Si está en CONNECTING, puede ser un error temporal
        if (readyState === EventSource.CLOSED) {
          setIsConnected(false);
          connection.current.status = 'error';

          // Marcar todos los agentes como desconectados
          ['pm', 'architect', 'developer'].forEach(agent => {
            updateAgentStatus(agent as AgentType, 'error', 'Connection lost');
          });

          // Close the current connection
          if (connection.current.eventSource) {
            connection.current.eventSource.close();
            connection.current.eventSource = null;
          }

          // Intentar reconectar si no hemos alcanzado el límite
          if (connection.current.reconnectAttempts < finalConfig.maxReconnectAttempts) {
            connection.current.reconnectAttempts++;
            const delay = Math.min(
              finalConfig.reconnectInterval * Math.pow(1.5, connection.current.reconnectAttempts - 1),
              10000 // Max 10 seconds
            );
            
            console.log(`🔄 Retrying orchestrator connection (attempt ${connection.current.reconnectAttempts}/${finalConfig.maxReconnectAttempts}) in ${delay}ms`);

            reconnectTimeout.current = setTimeout(() => {
              connect();
            }, delay);
          } else {
            console.error(`❌ Maximum reconnection attempts (${finalConfig.maxReconnectAttempts}) reached for orchestrator`);
            ['pm', 'architect', 'developer'].forEach(agent => {
              updateAgentStatus(agent as AgentType, 'error', 'Connection failed - max retries exceeded');
            });
          }
        } else if (readyState === EventSource.CONNECTING) {
          // Si está en CONNECTING, puede ser un error temporal durante la conexión inicial
          console.warn(`⚠️ Connection error while CONNECTING - may be temporary | readyState=${readyStateText}`);
          // No hacer nada, esperar a que se complete la conexión o se cierre
        }
      };

    } catch (error) {
      console.error(`Error creating SSE connection for orchestrator:`, error);
      setIsConnected(false);
    }
  }, [ensureSession, finalConfig.maxReconnectAttempts, finalConfig.reconnectInterval, getOrchestratorEndpoint, isMockMode, processSSEEvent, updateAgentStatus, loadDataFromBackend]);

  // Función para desconectar
  const disconnect = useCallback(() => {
    connectAttemptRef.current += 1;
    if (isMockMode) {
      setIsConnected(false);
      ['pm', 'architect', 'developer'].forEach(agent => {
        updateAgentStatus(agent as AgentType, 'idle');
      });
      return;
    }

    if (connection.current.eventSource) {
      connection.current.eventSource.close();
      connection.current.eventSource = null;
    }

    if (reconnectTimeout.current) {
      clearTimeout(reconnectTimeout.current);
      reconnectTimeout.current = null;
    }

    setIsConnected(false);
    connection.current.reconnectAttempts = 0;
    setDeveloperWorkspace(null);

    // Marcar todos los agentes como idle
    ['pm', 'architect', 'developer'].forEach(agent => {
      updateAgentStatus(agent as AgentType, 'idle');
    });
  }, [isMockMode, updateAgentStatus]);

  // Función para enviar mensaje al orquestador
  const sendMessage = useCallback(async (agent: AgentType, content: string, files?: File[]) => {
    try {
      const sessionId = sessionIdRef.current;
      if (!sessionId) {
        throw new Error('Session not ready');
      }

      // 🔥 Activar indicador de typing inmediatamente al enviar el mensaje
      // Activar typing lock para proteger el estado de eventos intermedios
      // El store se actualiza en activateTypingLock, NO usar updateAgentStatus para typing
      activateTypingLock(agent);
      console.log(`⌨️ Activando typing para ${agent} - mensaje enviado`);
      // NO actualizar agentStatus a 'typing' - el store es la fuente de verdad

      // Convertir archivos File a AttachedFile para el mensaje
      const attachedFiles: AttachedFile[] = files?.map(file => ({
        id: crypto.randomUUID(),
        file,
        name: file.name,
        size: file.size,
        type: file.type
      })) || [];

      // Agregar mensaje del usuario inmediatamente (UI optimista)
      const userMessage: AgentMessage = {
        id: Date.now().toString(),
        agent,
        event: 'user.message',
        content,
        timestamp: new Date(),
        data: { isUser: true },
        targetArea: 'chat',
        attachedFiles: attachedFiles.length > 0 ? attachedFiles : undefined,
      };
      addMessage(userMessage);
      
      // 🔥 Detectar si el usuario quiere ver el backlog
      if (agent === 'pm' && backlog) {
        const contentLower = content.toLowerCase();
        const backlogKeywords = ['sí', 'si', 'yes', 'mostrar backlog', 'ver backlog', 'muestra', 'muéstrame', 'quiero ver', 'muéstralo', 'déjame ver'];
        const userWantsBacklog = backlogKeywords.some(keyword => contentLower.includes(keyword));
        if (userWantsBacklog) {
          console.log('✅ User confirmed - showing backlog sidebar');
          setShowBacklog(true);
        }
      }

      // Control de mocks via variable de entorno
      // MOCK: Usar servicio centralizado
      if (isMockMode) {
        // Obtener respuesta del servicio mock
        const mockResponse = mockOrchestrator.getResponse(agent, content);

        // Si ya completó, no hacer nada más
        if (mockResponse.isComplete && !mockResponse.message) {
          updateAgentStatus(agent, 'connected');
          return;
        }

        // Simular typing - usar store
        typingStore.setTyping(agent, true);
        typingStore.setTypingLock(agent, true);

        // Enviar mensaje principal inmediatamente (sin delay)
        // Nota: En producción real, el mensaje llegará por SSE, aquí simulamos respuesta inmediata
        if (mockResponse.message) {
          // 🔥 Si el PMO completó, agregar bandera para switch automático
          const shouldSwitch = agent === 'pm' && mockResponse.isComplete;
          const assistantMessage: AgentMessage = {
            id: Date.now().toString() + '-' + Math.random().toString(36).substr(2, 9),
            agent,
            event: 'agent.message',
            content: mockResponse.message,
            timestamp: new Date(),
            data: { 
              isUser: false,
              ...(shouldSwitch ? { shouldSwitchToArchitect: true } : {})
            },
            targetArea: 'chat',
          };
          addMessage(assistantMessage);
          
          // 🔥 Desactivar typing lock y cambiar a connected cuando llega mensaje real
          setAgentStatus(prev => {
            const currentStatus = prev[agent]?.status;
            const isLocked = typingStore.getTypingLock(agent);
            const isTypingFromStore = typingStore.getTyping(agent);
            
            if (isLocked && isTypingFromStore) {
              deactivateTypingLock(agent);
              logTypingPipeline(agent, 'typing', 'connected', 'hide-typing', 'mock-message-received');
              return {
                ...prev,
                [agent]: {
                  ...prev[agent],
                  agent,
                  status: 'connected',
                  lastSeen: new Date(),
                  isSpinnerDiagrams: prev[agent]?.isSpinnerDiagrams,
                },
              };
            }
            return prev;
          });
          
          // 🔥 Si hay bandera, solicitar transición con modal
          if (shouldSwitch) {
            console.log('🎯 Transition requested: PMO -> Architect (from PMO completion)');
            if (onAgentTransitionRequestRef.current) {
              onAgentTransitionRequestRef.current('pm', 'architect');
            } else if (onAgentSwitchRef.current) {
              console.log('⚠️ No transition callback, switching directly');
              onAgentSwitchRef.current('architect');
            }
          }
        }

        // Mostrar dummy si corresponde (sin delay)
        if (mockResponse.showDummy) {
          if (agent === 'pm') {
            setShowPMODummy(true);
          } else if (agent === 'architect') {
            setShowArchitectDummy(true);
          }
        }

        // Enviar mensajes adicionales (para architect) - sin delays
        if (mockResponse.additionalMessages && mockResponse.additionalMessages.length > 0) {
          mockResponse.additionalMessages.forEach((additionalMsg) => {
            const additionalMessage: AgentMessage = {
              id: Date.now().toString() + '-' + Math.random().toString(36).substr(2, 9),
              agent,
              event: 'agent.message',
              content: additionalMsg.content,
              timestamp: new Date(),
              data: { isUser: false },
              targetArea: 'chat',
            };
            addMessage(additionalMessage);
          });
        }
        return;
      }

      // Flujo real: enviar al backend orquestador
      // Si hay archivos, usar endpoint de upload, sino usar endpoint normal
      const hasFiles = files && files.length > 0;
      const sendEndpoint = hasFiles 
        ? `${finalConfig.baseUrl}/v1/orchestrator/message/upload`
        : `${finalConfig.baseUrl}/v1/orchestrator/message`;
      
      // Debug logging
      console.log('🚀 Sending to:', sendEndpoint, {
        agent,
        sessionId,
        filesCount: files?.length ?? 0,
        contentLength: content.length,
        hasFiles
      });
      
      let response: Response;
      
      if (hasFiles) {
        // Enviar con archivos usando FormData
        const formData = new FormData();
        formData.append('session_id', sessionId);
        // Si no hay contenido pero hay archivos, usar un mensaje por defecto
        const messageContent = content && content.trim() ? content : 'Archivo adjunto';
        formData.append('content', messageContent);
        if (agent) {
          formData.append('agent', agent);
        }
        
        // Agregar cada archivo
        files.forEach((file) => {
          formData.append('files', file);
        });
        
        response = await fetch(sendEndpoint, {
          method: 'POST',
          body: formData,
          // No establecer Content-Type header, el navegador lo hará automáticamente con el boundary
        });
      } else {
        // Enviar sin archivos usando JSON
        const payload = {
          session_id: sessionId,
          message: content,
          agent: agent,
          project_id: projectIdRef.current ?? undefined,
          metadata: {}
        };
        
        response = await fetch(sendEndpoint, {
          method: 'POST',
          headers: {
            'Content-Type': 'application/json',
          },
          body: JSON.stringify(payload)
        });
      }
      
      if (!response.ok) {
        const errorText = await response.text();
        console.error('❌ Server error:', errorText);
        
        // Si la sesión no existe (404), intentar crearla automáticamente
        if (response.status === 404 && errorText.includes('Session not found')) {
          console.log('⚠️ Sesión no encontrada, intentando crear sesión automáticamente...');
          
          // Intentar crear la sesión si tenemos projectId
          if (projectIdRef.current) {
            try {
              const { ensureProjectSession } = await import('@/lib/session-api');
              const { useProjectStore } = await import('@/store/project-store');
              const projectStore = useProjectStore.getState();
              const project = projectStore.projects.find(p => p.id === projectIdRef.current);
              
              if (project) {
                const newSessionId = await ensureProjectSession({
                  projectId: project.id,
                  projectName: project.name,
                  description: project.description,
                });
                
                // Actualizar el sessionId y reintentar el mensaje
                sessionIdRef.current = newSessionId;
                updateResolvedSession(newSessionId);
                
                console.log('✅ Sesión creada automáticamente:', newSessionId);
                
                // Reintentar enviar el mensaje con la nueva sesión
                const retryPayload = {
                  session_id: newSessionId,
                  message: content,
                  agent: agent,
                  project_id: projectIdRef.current ?? undefined,
                  metadata: {}
                };
                
                const retryResponse = await fetch(sendEndpoint, {
                  method: 'POST',
                  headers: {
                    'Content-Type': 'application/json',
                  },
                  body: JSON.stringify(retryPayload)
                });
                
                if (retryResponse.ok) {
                  const retryResult = await retryResponse.json();
                  console.log('✅ Mensaje enviado después de crear sesión:', retryResult);
                  return;
                }
              }
            } catch (createError) {
              console.error('❌ Error al crear sesión automáticamente:', createError);
            }
          }
        }
        
        throw new Error(`Error ${response.status}: ${response.statusText}`);
      }

      const result = await response.json();
      console.log('✅ Message sent to orchestrator:', result);

    } catch (error) {
      console.error(`Error sending message to orchestrator:`, error);
      // 🔥 Limpiar typing lock en caso de error
      deactivateTypingLock(agent);
      // 🔥 Ocultar typing y mostrar error
      updateAgentStatus(agent, 'error', 'Failed to send message');
    }
  }, [addMessage, finalConfig.baseUrl, isMockMode, updateAgentStatus, backlog, setShowBacklog, activateTypingLock, deactivateTypingLock]);

  // Función para limpiar mensajes de un agente
  const clearMessages = useCallback((agent: AgentType) => {
    setMessages(prev => ({
      ...prev,
      [agent]: [],
    }));

    // Limpiar feedback visual
    updateVisualFeedback(agent, null);

    // Reset mock state usando el servicio
    if (isMockMode) {
      mockOrchestrator.reset(agent);
    }

    // Reset UI state
    if (agent === 'pm') {
      setShowPMODummy(false);
    } else if (agent === 'architect') {
      setShowArchitectDummy(false);
    }
  }, [isMockMode, updateVisualFeedback]);

  // Funciones mantenidas para compatibilidad con dummies
  const onPMODummyComplete = useCallback(() => {
    if (!isMockMode) {
      return;
    }
    console.log('🎯 PMO Dummy completed');

    // Verificar si ya completó usando el servicio mock
    if (mockOrchestrator.isAgentComplete('pm')) {
      console.log('🎯 PMO already completed, skipping');
      return;
    }

    const finalMessage: AgentMessage = {
      id: 'pm-final-message-' + Date.now() + '-' + Math.random().toString(36).substr(2, 9),
      agent: 'pm',
      event: 'agent.message',
      content: 'He terminado, ¿estás de acuerdo con pasar al Arquitecto la información?',
      timestamp: new Date(),
      data: { isUser: false, shouldSwitchToArchitect: true },
      targetArea: 'chat',
    };
    addMessage(finalMessage);
  }, [addMessage, isMockMode]);

  const onArchitectDummyComplete = useCallback(() => {
    if (!isMockMode) {
      return;
    }
    console.log('🎯 Architect Dummy completed');

    // Verificar si ya completó usando el servicio mock
    if (mockOrchestrator.isAgentComplete('architect')) {
      console.log('🎯 Architect already completed, skipping');
      return;
    }

    const finalMessage: AgentMessage = {
      id: 'architect-final-message-' + Date.now(),
      agent: 'architect',
      event: 'agent.message',
      content: 'He terminado el diagrama de arquitectura. ¿Estás de acuerdo con esta propuesta para pasársela al Developer?',
      timestamp: new Date(),
      data: { isUser: false, shouldSwitchToDeveloper: true },
      targetArea: 'chat',
    };
    addMessage(finalMessage);
  }, [addMessage, isMockMode]);

  // Cargar historial al iniciar o cuando cambia proyecto/sesión
  useEffect(() => {
    console.log('🔥 [DEBUG] useEffect de carga de historial - Check inicial', {
      hasParamsProjectId: !!params.projectId,
      paramsProjectId: params.projectId,
      hasParamsSessionId: !!params.sessionId,
      paramsSessionId: params.sessionId,
    });
    
    const loadHistory = async () => {
      const sessionId = sessionIdRef.current || params.sessionId;
      const projectId = projectIdRef.current || params.projectId;
      
      // 🔥 FIX: No cargar historial si no hay projectId (es más importante que sessionId)
      if (!projectId) {
        console.log('⚠️ No projectId available, skipping history load');
        return;
      }
      
      console.log('📚 Loading conversation history:', {
        sessionId,
        projectId,
        hasProjectId: !!projectId,
        baseUrl: finalConfig.baseUrl
      });
      const history = await loadConversationHistory(sessionId, projectId, finalConfig.baseUrl);
      
      if (history.length > 0) {
        console.log(`✅ Loaded ${history.length} messages from history`);
        // Agrupar mensajes por agente
        const groupedMessages: Record<AgentType, AgentMessage[]> = {
          pm: [],
          architect: [],
          developer: []
        };
        
        history.forEach((msg) => {
          const agentMessage: AgentMessage = {
            id: msg.id,
            agent: msg.agent as AgentType,
            event: msg.event,
            content: msg.data.content,
            timestamp: new Date(msg.timestamp),
            data: {
              ...msg.data,
              isUser: msg.data.isUser ?? false,  // 🔥 Asegurar que isUser esté definido
            },
            targetArea: 'chat'
          };
          groupedMessages[msg.agent as AgentType].push(agentMessage);
        });
        
        setMessages(groupedMessages);
      } else {
        console.log('ℹ️ No conversation history found');
      }
    };
    
    // 🔥 FIX: Cargar historial cada vez que cambie proyecto
    // Solo necesitamos projectId, sessionId es opcional dentro de loadHistory
    if (params.projectId) {
      loadHistory();
    }
  }, [params.projectId, finalConfig.baseUrl]); // 🔥 FIX: Recargar cuando cambien estas dependencias

  // Cleanup al desmontar
  useEffect(() => {
    return () => {
      // Limpiar todos los locks de typing antes de desconectar (usar store)
      typingStore.resetAll();
      disconnect();
    };
  }, [disconnect]);

  return {
    // Estados
    messages,
    agentStatus,
    isConnected,
    visualFeedback,
    backlog,  // 🔥 Exponer backlog
    showBacklog,  // 🔥 Exponer flag de visualización
    setShowBacklog,  // 🔥 Exponer setter para control manual
    ownerDiagram,  // 🔥 Exponer diagrama funcional del owner
    architectDiagrams,  // 🔥 Exponer diagramas del architect
    developerWorkspace,
    showPMODummy: isMockMode ? showPMODummy : false,
    pmoCompleted: isMockMode ? mockOrchestrator.isAgentComplete('pm') : false,
    showArchitectDummy: isMockMode ? showArchitectDummy : false,
    architectCompleted: isMockMode ? mockOrchestrator.isAgentComplete('architect') : false,
    isMockMode,
    sessionId: resolvedSessionId,

    // Acciones
    connect,
    disconnect,
    sendMessage,
    clearMessages,
    onPMODummyComplete,
    onArchitectDummyComplete,
    addMessage,
    sendArchitectAutoMessages,

    // Utilidades
    isAnyConnected: isConnected,
    connectedAgents: isConnected ? ['pm', 'architect', 'developer'] as AgentType[] : [],

    // Estado de parámetros
    hasRequiredParams: !!params.sessionId,
  };
}
