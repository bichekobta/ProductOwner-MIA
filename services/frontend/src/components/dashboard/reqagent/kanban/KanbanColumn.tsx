'use client';

import { useDroppable } from '@dnd-kit/core';
import { SortableContext, verticalListSortingStrategy } from '@dnd-kit/sortable';
import { GripVertical, Plus } from 'lucide-react';
import { Button } from '@/components/ui/button';
import { Badge } from '@/components/ui/badge';
import TaskCard from './TaskCard';
import { Task, TaskStatus } from '@/types/scrum-types';

interface KanbanColumnProps {
  id: TaskStatus;
  title: string;
  tasks: Task[];
  onTaskClick: (task: Task) => void;
  onAddTask: (status: TaskStatus) => void;
}

export default function KanbanColumn({
  id,
  title,
  tasks,
  onTaskClick,
  onAddTask
}: KanbanColumnProps) {
  const { setNodeRef } = useDroppable({ id });
  
  // Asegurar que tasks siempre sea un array
  const safeTasks = Array.isArray(tasks) ? tasks.filter(t => t) : [];

  return (
    <div
      ref={setNodeRef}
      className="flex flex-col w-80 bg-muted/30 rounded-lg shrink-0 h-full"
    >
      {/* Column Header */}
      <div className="flex items-center justify-between p-4 border-b border-border shrink-0">
        <div className="flex items-center gap-2">
          <GripVertical className="w-4 h-4 text-muted-foreground" />
          <h3 className="font-semibold text-sm">{title}</h3>
          <Badge variant="secondary" className="text-xs">
            {safeTasks.length}
          </Badge>
        </div>
        {/* Botón para añadir tareas (comentado para desactivar en producción) */}
        {/**
         * <Button 
         *   variant="ghost" 
         *   size="icon" 
         *   className="h-8 w-8"
         *   onClick={() => onAddTask(id)}
         * >
         *   <Plus className="w-4 h-4" />
         * </Button>
         */}
      </div>

      {/* Tasks Container */}
      <div className="flex-1 overflow-y-auto p-3">
        <SortableContext
          items={safeTasks.map(t => t.id)}
          strategy={verticalListSortingStrategy}
        >
          <div className="space-y-3">
            {safeTasks.map((task) => (
              <TaskCard
                key={task.id}
                task={task}
                onClick={() => onTaskClick(task)}
              />
            ))}
          </div>
        </SortableContext>

        {safeTasks.length === 0 && (
          <div className="text-center py-8 text-muted-foreground">
            <p className="text-sm">No hay tareas</p>
          </div>
        )}
      </div>
    </div>
  );
}
