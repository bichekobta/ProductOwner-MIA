/**
 * API functions for project management
 */

import { getClientApiBaseUrl } from '../api';
import { getToken, getCurrentUser } from '../auth';

export interface ProjectResponse {
  id: string;
  code?: string;
  name: string;
  description?: string;
  created_by: string;
  created_at: string;
  bootstrap?: string;
}

export interface ProjectsResponse {
  projects: ProjectResponse[];
}

export interface CreateProjectRequest {
  name: string;
  code?: string;
  description?: string;
  created_by?: string;
  files?: File[]; // Files currently ignored; project creation expects JSON
}

export interface CreateProjectPayload {
  name: string;
  code?: string;
  description?: string;
  created_by: string;
}

export interface UpdateProjectContextRequest {
  name?: string;
  code?: string;
}

/**
 * Get all projects from the backend (filtered by current user)
 */
export async function getProjects(): Promise<ProjectsResponse> {
  const baseUrl = getClientApiBaseUrl();
  const token = getToken();
  const currentUser = getCurrentUser();
  
  const headers: HeadersInit = {
    'Content-Type': 'application/json',
  };
  
  if (token) {
    headers['Authorization'] = `Bearer ${token}`;
  }
  
  // Usar el nuevo endpoint de orchestrator que filtra por user_id
  // baseUrl es http://localhost:8000, endpoint está en /v1/sessions/projects/list
  const userId = currentUser?.id;
  const url = userId 
    ? `${baseUrl}/v1/sessions/projects/list?user_id=${userId}`
    : `${baseUrl}/v1/sessions/projects/list`;
  
  const response = await fetch(url, {
    method: 'GET',
    headers,
  });

  if (!response.ok) {
    throw new Error(`Failed to get projects: ${response.statusText}`);
  }

  const data = await response.json();
  // El nuevo endpoint devuelve { projects: [...] }
  return { projects: data.projects || [] };
}

/**
 * Create a new project with optional file attachments
 */
export async function createProject(data: CreateProjectRequest): Promise<ProjectResponse> {
  const baseUrl = getClientApiBaseUrl();
  const token = getToken();

  const hasFiles = data.files && data.files.length > 0;
  const headers: HeadersInit = {};
  const currentUser = getCurrentUser();
  const createdBy = data.created_by || currentUser?.id || crypto.randomUUID();

  let body: BodyInit;

  if (hasFiles) {
    // Use multipart when files are provided so backend can ingest documents
    const formData = new FormData();
    formData.append('name', data.name);
    if (data.code) formData.append('code', data.code);
    if (data.description) formData.append('description', data.description);
    formData.append('created_by', createdBy);
    data.files!.forEach((file) => formData.append('files', file));
    body = formData;
    // Do not set Content-Type; browser sets boundary
  } else {
    const payload: CreateProjectPayload = {
      name: data.name,
      code: data.code,
      description: data.description,
      created_by: createdBy,
    };
    headers['Content-Type'] = 'application/json';
    body = JSON.stringify(payload);
  }

  if (token) {
    headers['Authorization'] = `Bearer ${token}`;
  }

  const response = await fetch(`${baseUrl}/v1/projects`, {
    method: 'POST',
    headers,
    body,
  });

  if (!response.ok) {
    // 🔒 Extraer mensaje de error específico del backend
    // Leer el body solo una vez
    const errorText = await response.text();
    let errorMessage = `Failed to create project: ${response.statusText}`;

    try {
      const errorData = JSON.parse(errorText);
      errorMessage = errorData.detail || errorData.message || errorMessage;
    } catch {
      // Si no es JSON, usar el texto directamente
      if (errorText) {
        errorMessage = errorText;
      }
    }

    throw new Error(errorMessage);
  }

  return response.json();
}

/**
 * Update project context
 */
export async function updateProjectContext(
  projectId: string,
  data: UpdateProjectContextRequest
): Promise<ProjectResponse> {
  const baseUrl = getClientApiBaseUrl();
  const token = getToken();
  
  const headers: HeadersInit = {
    'Content-Type': 'application/json',
  };
  
  if (token) {
    headers['Authorization'] = `Bearer ${token}`;
  }
  
  const response = await fetch(`${baseUrl}/v1/projects/${projectId}`, {
    method: 'PATCH', // El backend usa PATCH, no PUT
    headers,
    body: JSON.stringify(data),
  });

  if (!response.ok) {
    throw new Error(`Failed to update project: ${response.statusText}`);
  }

  return response.json();
}

/**
 * Delete a project
 */
export async function deleteProject(projectId: string): Promise<void> {
  const baseUrl = getClientApiBaseUrl();
  const token = getToken();
  
  const headers: HeadersInit = {
    'Content-Type': 'application/json',
  };
  
  if (token) {
    headers['Authorization'] = `Bearer ${token}`;
  }
  
  const response = await fetch(`${baseUrl}/v1/projects/${projectId}`, {
    method: 'DELETE',
    headers,
  });

  if (!response.ok) {
    throw new Error(`Failed to delete project: ${response.statusText}`);
  }
}
