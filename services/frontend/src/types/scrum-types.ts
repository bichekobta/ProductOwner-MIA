export type TaskPriority = 'low' | 'medium' | 'high';
export type TaskStatus = 'todo' | 'in-progress' | 'done' | 'blocked';
export type TaskType = 'epic' | 'story' | 'task' | 'bug';

export interface Task {
  id: string;
  title: string;
  description?: string;
  priority: TaskPriority;
  status: TaskStatus;
  type?: TaskType;
  epic?: string;
  sprint?: string;
  storyPoints?: number;
  assignee?: string; // User ID
  labels?: string[];
  createdAt: Date;
  updatedAt: Date;
  order: number; // Para ordenar dentro de columnas
}

export interface KanbanColumn {
  id: TaskStatus;
  title: string;
  tasks: Task[];
}

export interface TaskFilters {
  sprints: string[];
  epics: string[];
  types: TaskType[];
  assignees: string[];
  statuses: TaskStatus[];
}
