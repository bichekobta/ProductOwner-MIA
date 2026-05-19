'use client';

import { useState, useMemo, useEffect } from 'react';
import {
  DndContext,
  DragEndEvent,
  DragOverEvent,
  DragOverlay,
  DragStartEvent,
  PointerSensor,
  useSensor,
  useSensors,
  closestCorners
} from '@dnd-kit/core';
import { arrayMove } from '@dnd-kit/sortable';
import KanbanColumn from './kanban/KanbanColumn';
import TaskCard from './kanban/TaskCard';
import TaskEditModal from './kanban/TaskEditModal';
// import FilterPanel from './kanban/FilterPanel';
import { Task, TaskFilters, KanbanColumn as Column, TaskStatus } from '@/types/scrum-types';

interface BacklogData {
  epics?: Array<{
    name: string;
    description?: string;
    user_stories?: Array<{
      title: string;
      description?: string;
      priority?: string;
      estimate_story_points?: number;
      technical_tasks?: Array<{
        title: string;
        description?: string;
        type?: string;
        estimate_hours?: number;
      }>;
    }>;
    userStories?: Array<{
      title: string;
      description?: string;
      priority?: string;
      estimateStoryPoints?: number;
      technicalTasks?: Array<{
        title: string;
        description?: string;
        type?: string;
        estimateHours?: number;
      }>;
    }>;
  }>;
  stories?: Array<{
    title: string;
    description?: string;
    priority?: string;
    epic_name?: string;
  }>;
  tasks?: Array<{
    title: string;
    description?: string;
    parent?: string;
    estimate_hours?: number;
  }>;
}

interface KanbanBoardProps {
  backlog?: BacklogData | null;
}

// Función para transformar el backlog a tareas del Kanban
function transformBacklogToTasks(backlog: BacklogData | null | undefined): Task[] {
  if (!backlog) return [];

  const tasks: Task[] = [];
  let taskOrder = 0;

  // Procesar épicas y sus historias/tareas
  if (backlog.epics && backlog.epics.length > 0) {
    backlog.epics.forEach((epic) => {
      const stories = epic.user_stories || epic.userStories || [];
      
      stories.forEach((story) => {
        // Acceso seguro a technical_tasks/technicalTasks usando type assertion
        const storyAny = story as any;
        const technicalTasks = storyAny.technical_tasks || storyAny.technicalTasks || [];
        
        // Acceso seguro a estimate_story_points/estimateStoryPoints
        const storyPoints = storyAny.estimate_story_points || storyAny.estimateStoryPoints;
        
        // Agregar la historia como tarea
        tasks.push({
          id: `story-${epic.name}-${story.title}-${taskOrder}`,
          title: story.title,
          description: story.description,
          priority: mapPriority(story.priority),
          status: 'todo', // Por defecto todas en "todo"
          type: 'story',
          epic: epic.name,
          storyPoints: storyPoints,
          labels: [],
          createdAt: new Date(),
          updatedAt: new Date(),
          order: taskOrder++
        });

        // Agregar las tareas técnicas de la historia
        technicalTasks.forEach((techTask: any) => {
          // Acceso seguro a estimate_hours/estimateHours
          const estimateHours = techTask.estimate_hours || techTask.estimateHours;
          
          tasks.push({
            id: `task-${epic.name}-${story.title}-${techTask.title}-${taskOrder}`,
            title: techTask.title,
            description: techTask.description,
            priority: 'medium', // Por defecto medium para tareas técnicas
            status: 'todo',
            type: (techTask.type?.toLowerCase() as 'task' | 'bug') || 'task',
            epic: epic.name,
            storyPoints: estimateHours ? Math.ceil(estimateHours / 8) : undefined,
            labels: techTask.type ? [techTask.type] : [],
            createdAt: new Date(),
            updatedAt: new Date(),
            order: taskOrder++
          });
        });
      });
    });
  }

  // Procesar historias independientes (sin épica)
  if (backlog.stories && backlog.stories.length > 0) {
    backlog.stories.forEach((story) => {
      if (!story.epic_name) { // Solo historias sin épica
        tasks.push({
          id: `story-standalone-${story.title}-${taskOrder}`,
          title: story.title,
          description: story.description,
          priority: mapPriority(story.priority),
          status: 'todo',
          type: 'story',
          labels: [],
          createdAt: new Date(),
          updatedAt: new Date(),
          order: taskOrder++
        });
      }
    });
  }

  // Procesar tareas independientes (sin historia padre)
  if (backlog.tasks && backlog.tasks.length > 0) {
    backlog.tasks.forEach((task) => {
      if (!task.parent) { // Solo tareas sin padre
        tasks.push({
          id: `task-standalone-${task.title}-${taskOrder}`,
          title: task.title,
          description: task.description,
          priority: 'medium',
          status: 'todo',
          type: 'task',
          labels: [],
          createdAt: new Date(),
          updatedAt: new Date(),
          order: taskOrder++
        });
      }
    });
  }

  return tasks;
}

// Función para mapear prioridades del backlog a las del Kanban
function mapPriority(priority?: string): 'low' | 'medium' | 'high' {
  if (!priority) return 'medium';
  const lowerPriority = priority.toLowerCase();
  if (lowerPriority.includes('high') || lowerPriority.includes('alta')) return 'high';
  if (lowerPriority.includes('low') || lowerPriority.includes('baja')) return 'low';
  return 'medium';
}

export default function KanbanBoard({ backlog }: KanbanBoardProps = {}) {
  // Transformar backlog a tareas - asegurar que siempre sea un array
  const transformedTasks = useMemo(() => {
    const tasks = transformBacklogToTasks(backlog);
    return Array.isArray(tasks) ? tasks : [];
  }, [backlog]);
  
  // Estado de tareas con sincronización del backlog - siempre inicializar como array
  const [tasks, setTasks] = useState<Task[]>(transformedTasks || []);

  // Actualizar tareas cuando cambia el backlog, preservando estado de drag & drop
  useEffect(() => {
    const newTasks = transformBacklogToTasks(backlog);
    // Asegurar que newTasks sea un array válido
    const safeNewTasks = Array.isArray(newTasks) ? newTasks : [];
    
    // Preservar el estado (status, order) de las tareas existentes si tienen el mismo ID
    setTasks((prevTasks: Task[]) => {
      const safePrevTasks = Array.isArray(prevTasks) ? prevTasks : [];
      const taskMap = new Map(safePrevTasks.map((t: Task) => [t.id, t]));
      return safeNewTasks.map((newTask: Task) => {
        const existing = taskMap.get(newTask.id);
        if (existing) {
          // Mantener status y order si la tarea ya existe (preserva cambios del usuario)
          return { ...newTask, status: existing.status, order: existing.order };
        }
        // Nueva tarea: agregar al final
        return newTask;
      });
    });
  }, [backlog]);

  const [activeTask, setActiveTask] = useState<Task | null>(null);
  const [editingTask, setEditingTask] = useState<Task | null>(null);
  // const [filters, setFilters] = useState<TaskFilters>({
  //   sprints: [],
  //   epics: [],
  //   types: [],
  //   assignees: [],
  //   statuses: []
  // });

  // Sensores para drag & drop
  const sensors = useSensors(
    useSensor(PointerSensor, {
      activationConstraint: {
        distance: 8,
      },
    })
  );

  // Columnas del Kanban
  const columns: Column[] = [
    { id: 'todo', title: 'To Do', tasks: [] },
    { id: 'in-progress', title: 'In Progress', tasks: [] },
    { id: 'done', title: 'Done', tasks: [] },
  ];

  // // Filtrar tareas (deshabilitado)
  // const filteredTasks = useMemo(() => {
  //   return tasks.filter(task => {
  //     if (filters.sprints.length > 0 && !filters.sprints.includes(task.sprint || '')) {
  //       return false;
  //     }
  //     if (filters.epics.length > 0 && !filters.epics.includes(task.epic || '')) {
  //       return false;
  //     }
  //     if (filters.types.length > 0 && task.type && !filters.types.includes(task.type)) {
  //       return false;
  //     }
  //     if (filters.assignees.length > 0 && !filters.assignees.includes(task.assignee || '')) {
  //       return false;
  //     }
  //     if (filters.statuses.length > 0 && !filters.statuses.includes(task.status)) {
  //       return false;
  //     }
  //     return true;
  //   });
  // }, [tasks, filters]);

  // Organizar tareas por columna
  const organizedColumns = useMemo(() => {
    // Uso directo de tareas sin filtro - asegurar que tasks siempre sea un array
    const safeTasks = Array.isArray(tasks) ? tasks : [];
    return columns.map(column => ({
      ...column,
      tasks: safeTasks
        .filter(task => task && task.status === column.id)
        .sort((a, b) => (a.order || 0) - (b.order || 0))
    }));
  }, [tasks]);

  // Valores únicos (se mantienen para el modal de edición)
  const safeTasksArray = useMemo(() => Array.isArray(tasks) ? tasks : [], [tasks]);
  
  const availableSprints = useMemo(() => 
    [...new Set(safeTasksArray.map(t => t.sprint).filter(Boolean) as string[])].sort(),
    [safeTasksArray]
  );

  const availableEpics = useMemo(() => 
    [...new Set(safeTasksArray.map(t => t.epic).filter(Boolean) as string[])].sort(),
    [safeTasksArray]
  );

  const availableAssignees = useMemo(() => 
    [...new Set(safeTasksArray.map(t => t.assignee).filter(Boolean) as string[])].sort(),
    [safeTasksArray]
  );

  // Handlers de Drag & Drop
  const handleDragStart = (event: DragStartEvent) => {
    const safeTasks = Array.isArray(tasks) ? tasks : [];
    const task = safeTasks.find(t => t && t.id === event.active.id);
    setActiveTask(task || null);
  };

  const handleDragOver = (event: DragOverEvent) => {
    const { active, over } = event;
    if (!over) return;

    const activeId = active.id as string;
    const overId = over.id as string;

    const safeTasks = Array.isArray(tasks) ? tasks : [];
    const activeTask = safeTasks.find(t => t && t.id === activeId);
    if (!activeTask) return;

    // Si se suelta sobre una columna
    if (['todo', 'in-progress', 'done'].includes(overId)) {
      const newStatus = overId as TaskStatus;
      if (activeTask.status !== newStatus) {
        const safeTasks = Array.isArray(tasks) ? tasks : [];
        setTasks(safeTasks.map(t =>
          t && t.id === activeId
            ? { ...t, status: newStatus, updatedAt: new Date() }
            : t
        ));
      }
    }
  };

  const handleDragEnd = (event: DragEndEvent) => {
    const { active, over } = event;
    setActiveTask(null);

    if (!over || active.id === over.id) return;

    const activeId = active.id as string;
    const overId = over.id as string;

    const safeTasks = Array.isArray(tasks) ? tasks : [];
    const activeTask = safeTasks.find(t => t && t.id === activeId);
    const overTask = safeTasks.find(t => t && t.id === overId);

    if (!activeTask) return;

    // Reordenar dentro de la misma columna
    if (overTask && activeTask.status === overTask.status) {
      const tasksInColumn = safeTasks
        .filter(t => t && t.status === activeTask.status)
        .sort((a, b) => (a.order || 0) - (b.order || 0));

      const oldIndex = tasksInColumn.findIndex(t => t && t.id === activeId);
      const newIndex = tasksInColumn.findIndex(t => t && t.id === overId);

      if (oldIndex === -1 || newIndex === -1) return;

      const reorderedTasks = arrayMove(tasksInColumn, oldIndex, newIndex);
      
      // Actualizar orden
      const updatedTasks = safeTasks.map(t => {
        if (!t) return t;
        const newOrder = reorderedTasks.findIndex(rt => rt && rt.id === t.id);
        return newOrder !== -1 && t.status === activeTask.status
          ? { ...t, order: newOrder }
          : t;
      });

      setTasks(updatedTasks);
    }
  };

  // Handler para editar tarea
  const handleTaskClick = (task: Task) => {
    setEditingTask(task);
  };

  // Handler para guardar tarea editada
  const handleSaveTask = (updatedTask: Task) => {
    const safeTasks = Array.isArray(tasks) ? tasks : [];
    setTasks(safeTasks.map(t => t && t.id === updatedTask.id ? updatedTask : t));
    setEditingTask(null);
  };

  // Handler para agregar nueva tarea
  const handleAddTask = (status: TaskStatus) => {
    const safeTasks = Array.isArray(tasks) ? tasks : [];
    const newTask: Task = {
      id: `${Date.now()}`,
      title: 'Nueva tarea',
      description: '',
      priority: 'medium',
      status,
      createdAt: new Date(),
      updatedAt: new Date(),
      order: safeTasks.filter(t => t && t.status === status).length
    };
    setTasks([...safeTasks, newTask]);
    setEditingTask(newTask);
  };
  // Limpiar filtros
  // const handleClearFilters = () => {
  //   setFilters({
  //     sprints: [],
  //     epics: [],
  //     types: [],
  //     assignees: [],
  //     statuses: []
  //   });
  // };

  return (
    
    <div className="h-full w-full flex flex-col">
      {/* Panel de filtros (comentado para desactivar en producción) */}
      {/**
       * <div className="px-4 py-3 border-b bg-background shrink-0">
       *   <FilterPanel
       *     filters={filters}
       *     availableSprints={availableSprints}
       *     availableEpics={availableEpics}
       *     availableAssignees={availableAssignees}
       *     onFiltersChange={setFilters}
       *     onClearFilters={handleClearFilters}
       *   />
       * </div>
       */}
        
      {/* Kanban Board */}
      <div className="flex-1 overflow-x-auto p-4">
        <DndContext
          sensors={sensors}
          collisionDetection={closestCorners}
          onDragStart={handleDragStart}
          onDragOver={handleDragOver}
          onDragEnd={handleDragEnd}
        >
          {/* Columnas del Kanban */}
          <div className="flex gap-4 h-full max-w-full">
            {organizedColumns.map((column) => (
              <KanbanColumn
                key={column.id}
                id={column.id}
                title={column.title}
                tasks={column.tasks}
                onTaskClick={handleTaskClick}
                onAddTask={handleAddTask}
              />
            ))}
          </div>
          

          <DragOverlay>
            {activeTask ? (
              <div className="rotate-3 opacity-80">
                <TaskCard task={activeTask} onClick={() => {}} />
              </div>
            ) : null}
          </DragOverlay>
        </DndContext>
      </div>

      {/* Modal de edición */}
      <TaskEditModal
        task={editingTask}
        isOpen={!!editingTask}
        onClose={() => setEditingTask(null)}
        onSave={handleSaveTask}
        availableEpics={availableEpics}
        availableSprints={availableSprints}
        availableAssignees={availableAssignees}
      />
    </div>
  );
}
