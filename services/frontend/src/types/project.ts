export interface Project {
  id: string;
  name: string;
  description?: string;
  code?: string;  // Jira project key
  createdAt: Date;
  updatedAt: Date;
  status: 'active' | 'archived' | 'completed';
}

export interface ProjectStore {
  projects: Project[];
  currentProject: Project | null;
  isLoading: boolean;
  error: string | null;
  hasHydrated: boolean; // 🔥 FIX: Track if store has been hydrated from localStorage

  // Async methods
  loadProjects: () => Promise<void>;
  addProject: (project: Omit<Project, 'id' | 'createdAt' | 'updatedAt'>, files?: File[]) => Promise<Project>;
  updateProject: (id: string, updates: Partial<Project>) => Promise<void>;
  deleteProject: (id: string) => Promise<void>; // Now async (soft delete)

  // Sync methods
  setCurrentProject: (project: Project | null) => void;
  getProjectById: (id: string) => Project | undefined;
}
