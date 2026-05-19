"use client";

import { create } from 'zustand';
import { getClientApiBaseUrl } from '@/lib/api';
import { getToken, handleUnauthorized } from '@/lib/auth';

export interface MCPCredential {
  id: string;
  name: string;  // Nombre del MCP (ej: "Jira Production", "GitHub Personal")
  type: 'github' | 'jira' | 'confluence';
  credentials: {
    // GitHub
    token?: string;
    url?: string;
    
    // Jira / Confluence
    username?: string;
    api_token?: string;
    personal_token?: string;
    
    // OAuth2
    client_id?: string;
    client_secret?: string;
    access_token?: string;
    refresh_token?: string;
    cloud_id?: string;
    scope?: string;
    
    // Custom
    [key: string]: string | undefined;
  };
  is_active: boolean;
  created_at: string;
  updated_at: string;
  metadata?: {
    url?: string;
    username?: string;
    cloud_id?: string;
  };
}

export interface GitHubConfig {
  token: string;
  username: string;
  defaultOrg?: string;
  autoCreateRepo: boolean;  // Crear repo automáticamente al crear proyecto
  repoVisibility: 'public' | 'private';
  enableIssues: boolean;
  enableProjects: boolean;
}

interface CredentialsState {
  mcpCredentials: MCPCredential[];
  githubConfig: GitHubConfig | null;
  isLoading: boolean;
  error: string | null;
}

interface CredentialsStore extends CredentialsState {
  // Initialization
  fetchCredentials: () => Promise<void>;
  
  // MCP Credentials - Now async (API calls)
  addMCPCredential: (credential: Omit<MCPCredential, 'id' | 'created_at' | 'updated_at'>) => Promise<void>;
  updateMCPCredential: (id: string, updates: Partial<MCPCredential>) => Promise<void>;
  deleteMCPCredential: (id: string) => Promise<void>;
  getMCPCredential: (type: MCPCredential['type']) => MCPCredential | undefined;
  
  // GitHub Config (legacy - uses GitHub MCP credential under the hood)
  setGitHubConfig: (config: GitHubConfig) => Promise<void>;
  clearGitHubConfig: () => Promise<void>;
  
  // Utilities
  clearAll: () => void;
}

export const useCredentialsStore = create<CredentialsStore>()((set, get) => ({
  mcpCredentials: [],
  githubConfig: null,
  isLoading: false,
  error: null,

  // ============================================
  // FETCH CREDENTIALS FROM API
  // ============================================
  fetchCredentials: async () => {
    // 🔒 Only run in browser, not during SSR
    if (typeof window === 'undefined') {
      console.warn('⚠️ fetchCredentials called during SSR, skipping');
      return;
    }

    set({ isLoading: true, error: null });
    
    try {
      const token = getToken();
      
      if (!token) {
        console.warn('⚠️ No authentication token found, skipping credentials fetch');
        set({ isLoading: false, error: null });
        return;
      }

      const baseUrl = getClientApiBaseUrl();
      
      const response = await fetch(`${baseUrl}/v1/credentials`, {
        method: 'GET',
        headers: {
          'Authorization': `Bearer ${token}`,
          'Content-Type': 'application/json',
        },
      });
      
      if (!response.ok) {
        if (response.status === 401) {
          handleUnauthorized(); // Redirige automáticamente a /login
          return; // Salir sin error para evitar mensajes en UI
        }
        throw new Error(`Failed to fetch credentials: ${response.statusText}`);
      }
      
      const data = await response.json();
      const allCredentials: MCPCredential[] = data.credentials || data;
      
      // 🔒 Filtrar solo credenciales activas
      const credentials = allCredentials.filter((c) => c.is_active !== false);
      
      // Extract GitHub config if exists
      const githubCred = credentials.find((c) => c.type === 'github' && c.is_active);
      const githubConfig: GitHubConfig | null = (githubCred && githubCred.credentials) ? {
        token: githubCred.credentials.token || '',
        username: githubCred.credentials.username || githubCred.metadata?.username || '',
        defaultOrg: undefined,
        autoCreateRepo: true,
        repoVisibility: 'private',
        enableIssues: true,
        enableProjects: true,
      } : null;
      
      set({
        mcpCredentials: credentials,
        githubConfig,
        isLoading: false,
      });
    } catch (error) {
      console.error('❌ Failed to fetch credentials:', error);
      set({
        error: error instanceof Error ? error.message : 'Failed to fetch credentials',
        isLoading: false,
      });
    }
  },

  // ============================================
  // ADD MCP CREDENTIAL
  // ============================================
  addMCPCredential: async (credential) => {
    set({ isLoading: true, error: null });
    
    try {
      const baseUrl = getClientApiBaseUrl();
      const token = getToken();
      
      if (!token) {
        throw new Error('No authentication token found');
      }
      
      const response = await fetch(`${baseUrl}/v1/credentials`, {
        method: 'POST',
        headers: {
          'Authorization': `Bearer ${token}`,
          'Content-Type': 'application/json',
        },
        body: JSON.stringify(credential),
      });
      
      if (!response.ok) {
        const errorData = await response.json().catch(() => ({}));
        throw new Error(errorData.detail || `Failed to create credential: ${response.statusText}`);
      }
      
      const newCredential: MCPCredential = await response.json();
      
      set((state) => ({
        mcpCredentials: [...state.mcpCredentials, newCredential],
        isLoading: false,
      }));
    } catch (error) {
      console.error('Failed to add credential:', error);
      set({
        error: error instanceof Error ? error.message : 'Failed to add credential',
        isLoading: false,
      });
      throw error;
    }
  },

  // ============================================
  // UPDATE MCP CREDENTIAL
  // ============================================
  updateMCPCredential: async (id, updates) => {
    set({ isLoading: true, error: null });
    
    try {
      const baseUrl = getClientApiBaseUrl();
      const token = getToken();
      
      if (!token) {
        throw new Error('No authentication token found');
      }
      
      const response = await fetch(`${baseUrl}/v1/credentials/${id}`, {
        method: 'PUT',
        headers: {
          'Authorization': `Bearer ${token}`,
          'Content-Type': 'application/json',
        },
        body: JSON.stringify(updates),
      });
      
      if (!response.ok) {
        const errorData = await response.json().catch(() => ({}));
        throw new Error(errorData.detail || `Failed to update credential: ${response.statusText}`);
      }
      
      const updatedCredential: MCPCredential = await response.json();
      
      set((state) => ({
        mcpCredentials: state.mcpCredentials.map((cred) =>
          cred.id === id ? updatedCredential : cred
        ),
        isLoading: false,
      }));
    } catch (error) {
      console.error('Failed to update credential:', error);
      set({
        error: error instanceof Error ? error.message : 'Failed to update credential',
        isLoading: false,
      });
      throw error;
    }
  },

  // ============================================
  // DELETE MCP CREDENTIAL
  // ============================================
  deleteMCPCredential: async (id) => {
    set({ isLoading: true, error: null });
    
    try {
      const baseUrl = getClientApiBaseUrl();
      const token = getToken();
      
      if (!token) {
        throw new Error('No authentication token found');
      }
      
      // 🔍 Obtener la credencial antes de eliminarla para verificar si es GitHub
      const credToDelete = get().mcpCredentials.find((cred) => cred.id === id);
      const isGitHubCredential = credToDelete?.type === 'github';
      
      const response = await fetch(`${baseUrl}/v1/credentials/${id}`, {
        method: 'DELETE',
        headers: {
          'Authorization': `Bearer ${token}`,
        },
      });
      
      if (!response.ok) {
        const errorData = await response.json().catch(() => ({}));
        throw new Error(errorData.detail || `Failed to delete credential: ${response.statusText}`);
      }
      
      // ✅ Limpiar credencial del array y githubConfig si es GitHub
      set((state) => {
        const updatedCredentials = state.mcpCredentials.filter((cred) => cred.id !== id);
        // 🔒 Si se eliminó la credencial de GitHub, limpiar también githubConfig
        const shouldClearGitHubConfig = isGitHubCredential || 
          !updatedCredentials.some((c) => c.type === 'github' && c.is_active);
        
        return {
          mcpCredentials: updatedCredentials,
          githubConfig: shouldClearGitHubConfig ? null : state.githubConfig,
          isLoading: false,
        };
      });
    } catch (error) {
      console.error('Failed to delete credential:', error);
      set({
        error: error instanceof Error ? error.message : 'Failed to delete credential',
        isLoading: false,
      });
      throw error;
    }
  },

  // ============================================
  // GET MCP CREDENTIAL BY TYPE
  // ============================================
  getMCPCredential: (type) => {
    return get().mcpCredentials.find(
      (cred) => cred.type === type && cred.is_active
    );
  },

  // ============================================
  // SET GITHUB CONFIG (Legacy - creates GitHub MCP credential)
  // ============================================
  setGitHubConfig: async (config) => {
    // Check if GitHub credential already exists
    const existingGithubCred = get().mcpCredentials.find((c) => c.type === 'github');
    
    if (existingGithubCred) {
      // Update existing
      await get().updateMCPCredential(existingGithubCred.id, {
        credentials: {
          token: config.token,
          url: 'https://api.github.com',
        },
        is_active: true,
      });
    } else {
      // Create new
      await get().addMCPCredential({
        name: 'GitHub',
        type: 'github',
        credentials: {
          token: config.token,
          url: 'https://api.github.com',
        },
        is_active: true,
      });
    }
    
    set({ githubConfig: config });
  },

  // ============================================
  // CLEAR GITHUB CONFIG
  // ============================================
  clearGitHubConfig: async () => {
    const githubCred = get().mcpCredentials.find((c) => c.type === 'github');
    
    if (githubCred) {
      await get().deleteMCPCredential(githubCred.id);
    }
    
    set({ githubConfig: null });
  },

  // ============================================
  // CLEAR ALL (Local only)
  // ============================================
  clearAll: () => {
    set({
      mcpCredentials: [],
      githubConfig: null,
      error: null,
    });
  },
}));
