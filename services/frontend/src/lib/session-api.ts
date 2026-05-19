/**
 * Session API utilities for project session management
 */

import { getClientApiBaseUrl } from './api';
import { getOrCreateSessionId } from './session';

export interface ProjectSessionData {
  session_id: string;
  project_id?: string;
  project_name?: string;
  current_phase?: string;
  status?: string;
  context?: Record<string, any>;
}

export interface EnsureProjectSessionOptions {
  projectId?: string;
  projectName?: string;
  description?: string;
  context?: Record<string, any>;
}

/**
 * Ensure a project session exists and return its ID
 */
export async function ensureProjectSession(
  options?: EnsureProjectSessionOptions | string
): Promise<string> {
  // Handle both string (legacy) and object parameters
  const opts = typeof options === 'string' 
    ? { projectName: options } 
    : options || {};
  
  if (!opts.projectId || !opts.projectName) {
    throw new Error('projectId and projectName are required to create a session');
  }

  const baseUrl = getClientApiBaseUrl();
  
  try {
    // Intentar crear la sesión en el backend
    const response = await fetch(`${baseUrl}/v1/sessions`, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
      },
      body: JSON.stringify({
        project_name: opts.projectName,
        initial_context: {
          project_id: opts.projectId,
          ...(opts.context || {}),
        },
      }),
      cache: 'no-store', // 🔥 Always hit the network
    });

    if (!response.ok) {
      // Si la sesión ya existe o hay otro error, intentar obtenerla
      if (response.status === 409 || response.status === 400) {
        // Buscar sesiones existentes para este proyecto
        const listResponse = await fetch(`${baseUrl}/v1/sessions`, {
          method: 'GET',
          headers: {
            'Content-Type': 'application/json',
          },
          cache: 'no-store', // 🔥 Always hit the network
        });
        
        if (listResponse.ok) {
          const data = await listResponse.json();
          const sessions = data.sessions || [];
          const existingSession = sessions.find((s: any) => s.project_id === opts.projectId);
          if (existingSession) {
            // Guardar el session_id en localStorage
            if (opts.projectId) {
              localStorage.setItem(`session_id_${opts.projectId}`, existingSession.session_id);
            }
            return existingSession.session_id;
          }
        }
      }
      
      const errorText = await response.text();
      throw new Error(`Failed to create session: ${errorText || response.statusText}`);
    }

    const sessionData = await response.json();
    const sessionId = sessionData.session_id || sessionData.id;
    
    // Guardar el session_id en localStorage
    if (opts.projectId && sessionId) {
      localStorage.setItem(`session_id_${opts.projectId}`, sessionId);
    }
    
    return sessionId;
  } catch (error) {
    console.error('Error ensuring project session:', error);
    // Fallback: usar session_id de localStorage si existe
    const fallbackSessionId = getOrCreateSessionId(opts.projectId);
    console.warn('Using fallback session ID:', fallbackSessionId);
    return fallbackSessionId;
  }
}

/**
 * Get current project session
 */
export async function getProjectSession(sessionId: string): Promise<ProjectSessionData | null> {
  try {
    const baseUrl = getClientApiBaseUrl();
    const response = await fetch(`${baseUrl}/v1/sessions/${sessionId}`, {
      method: 'GET',
      headers: {
        'Content-Type': 'application/json',
      },
      cache: 'no-store', // 🔥 Always hit the network
    });

    if (!response.ok) {
      return null;
    }

    return response.json();
  } catch (error) {
    console.error('Failed to get project session:', error);
    return null;
  }
}

/**
 * Create or update a project session context
 */
export async function upsertProjectSession(
  sessionId: string,
  data: Partial<ProjectSessionData>
): Promise<ProjectSessionData> {
  const baseUrl = getClientApiBaseUrl();
  const response = await fetch(`${baseUrl}/v1/sessions/${sessionId}/context`, {
    method: 'PUT',
    headers: {
      'Content-Type': 'application/json',
    },
    body: JSON.stringify(data),
  });

  if (!response.ok) {
    throw new Error(`Failed to upsert project session: ${response.statusText}`);
  }

  const result = await response.json();
  return result.session || result;
}

/**
 * Update project session status/phase
 */
export async function updateSessionStatus(
  sessionId: string,
  updates: { current_phase?: string; status?: string; context?: Record<string, any> }
): Promise<ProjectSessionData> {
  const baseUrl = getClientApiBaseUrl();
  const useContextEndpoint =
    updates.context &&
    Object.keys(updates).every(key => key === 'context' || updates[key as keyof typeof updates] === undefined);

  const endpoint = useContextEndpoint
    ? `${baseUrl}/v1/sessions/${sessionId}/context`
    : `${baseUrl}/v1/sessions/${sessionId}`;

  const response = await fetch(endpoint, {
    method: useContextEndpoint ? 'PUT' : 'PATCH',
    headers: {
      'Content-Type': 'application/json',
    },
    body: JSON.stringify(useContextEndpoint ? updates.context : updates),
  });

  if (!response.ok) {
    throw new Error(`Failed to update project session: ${response.statusText}`);
  }

  const result = await response.json();
  return result.session || result;
}
