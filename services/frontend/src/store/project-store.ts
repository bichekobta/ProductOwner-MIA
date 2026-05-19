"use client";

import { create } from 'zustand';
import { persist } from 'zustand/middleware';
import { Project, ProjectStore } from '@/types/project';
import { createProject as createProjectAPI, getProjects, updateProjectContext, deleteProject as deleteProjectAPI } from '@/lib/api/projects';

export const useProjectStore = create<ProjectStore>()(
  persist(
    (set, get) => ({
      projects: [],
      currentProject: null,
      isLoading: false,
      error: null,
      hasHydrated: false, // 🔥 FIX: Track hydration state

  // Load projects from backend
  loadProjects: async () => {
    set({ isLoading: true, error: null });
    try {
      const response = await getProjects();
      const projects: Project[] = response.projects
        .map((project) => ({
          id: project.id,
          name: project.name,
          description: project.code || '',
          status: 'active' as 'active' | 'archived' | 'completed',
          createdAt: new Date(project.created_at),
          updatedAt: new Date(project.created_at), // Use created_at as default
        }));
      
      set({ projects, isLoading: false });
    } catch (error) {
      console.error('Error loading projects:', error);
      set({ error: error instanceof Error ? error.message : 'Failed to load projects', isLoading: false });
    }
  },

  // Create project in backend
  addProject: async (projectData, files) => {
    set({ isLoading: true, error: null });
    try {
      const response = await createProjectAPI({
        name: projectData.name,
        description: projectData.description,
        files: files, // Pass files to API (multipart)
      });

      const newProject: Project = {
        id: response.id,
        name: response.name,
        description: response.description || response.code || '',
        status: 'active' as 'active' | 'archived' | 'completed',
        createdAt: new Date(response.created_at),
        updatedAt: new Date(response.created_at),
      };

      set((state) => ({
        projects: [...state.projects, newProject],
        currentProject: newProject,
        isLoading: false,
      }));

      return newProject;
    } catch (error) {
      console.error('Error creating project:', error);

      // Extraer mensaje de error específico del backend
      const errorMessage = error instanceof Error
        ? error.message
        : 'Failed to create project';

      set({ error: errorMessage, isLoading: false });
      throw error;
    }
  },

  // Update project (sync with backend)
  updateProject: async (id, updates) => {
    set({ isLoading: true, error: null });
    try {
      // Update in backend
      await updateProjectContext(id, {
        name: updates.name,
        code: updates.description,
      });

      // Update local state
      set((state) => ({
            projects: state.projects.map((project) =>
              project.id === id
                ? { ...project, ...updates, updatedAt: new Date() }
                : project
            ),
            currentProject: state.currentProject?.id === id 
              ? { ...state.currentProject, ...updates, updatedAt: new Date() }
              : state.currentProject,
            isLoading: false,
          }));
        } catch (error) {
          console.error('Error updating project:', error);
          set({ error: error instanceof Error ? error.message : 'Failed to update project', isLoading: false });
          throw error;
        }
      },

      // Delete project (hard delete - permanently removes from database)
      deleteProject: async (id) => {
        set({ isLoading: true, error: null });
        try {
          // Hard delete: Remove from database permanently
          await deleteProjectAPI(id);

          // Remove from local state immediately
          set((state) => ({
            projects: state.projects.filter((project) => project.id !== id),
            currentProject: state.currentProject?.id === id ? null : state.currentProject,
            isLoading: false,
          }));
        } catch (error) {
          console.error('Error deleting project:', error);
          set({ error: error instanceof Error ? error.message : 'Failed to delete project', isLoading: false });
          throw error;
        }
      },

      setCurrentProject: (project) => {
        set({ currentProject: project });
      },

      getProjectById: (id) => {
        return get().projects.find((project) => project.id === id);
      },
    }),
    {
      name: 'project-store',
      partialize: (state) => ({
        currentProject: state.currentProject,
      }),
      version: 1,
      // 🔥 FIX: Custom serialization to handle Date objects + SSR protection
      storage: {
        getItem: (name) => {
          if (typeof window === 'undefined') return null; // SSR protection
          
          const str = localStorage.getItem(name);
          if (!str) return null;
          
          try {
            const data = JSON.parse(str);
            console.log('🔍 Loading from localStorage:', name, data);
            
            // Convert date strings back to Date objects
            if (data.state?.currentProject) {
              const project = data.state.currentProject;
              console.log('📦 Found currentProject in storage:', {
                id: project.id,
                name: project.name,
                createdAt: project.createdAt,
                updatedAt: project.updatedAt
              });
              
              if (project.createdAt) {
                project.createdAt = new Date(project.createdAt);
              }
              if (project.updatedAt) {
                project.updatedAt = new Date(project.updatedAt);
              }
            } else {
              console.log('⚠️ No currentProject found in localStorage');
            }
            return data;
          } catch (e) {
            console.error('Error parsing project store from localStorage:', e);
            return null;
          }
        },
        setItem: (name, value) => {
          if (typeof window === 'undefined') return; // SSR protection
          
          try {
            console.log('💾 Saving to localStorage:', name, value);
            localStorage.setItem(name, JSON.stringify(value));
          } catch (e) {
            console.error('Error saving project store to localStorage:', e);
          }
        },
        removeItem: (name) => {
          if (typeof window === 'undefined') return; // SSR protection
          localStorage.removeItem(name);
        },
      },
      onRehydrateStorage: () => (state) => {
        // 🔥 FIX: Mark store as hydrated when localStorage data is restored
        if (state) {
          state.hasHydrated = true;
          console.log('✅ Project store hydrated:', {
            hasCurrentProject: !!state.currentProject,
            projectId: state.currentProject?.id,
            projectName: state.currentProject?.name
          });
        }
      },
    }
  )
);
