'use client';

import { useSortable } from '@dnd-kit/sortable';
import { CSS } from '@dnd-kit/utilities';
import { GripVertical, AlertCircle, CheckCircle2, Circle } from 'lucide-react';
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card';
import { Badge } from '@/components/ui/badge';
import { Avatar, AvatarFallback } from '@/components/ui/avatar';
import { Task } from '@/types/scrum-types';

interface TaskCardProps {
  task: Task;
  onClick: () => void;
}

export default function TaskCard({ task, onClick }: TaskCardProps) {
  const {
    attributes,
    listeners,
    setNodeRef,
    transform,
    transition,
    isDragging
  } = useSortable({ id: task.id });

  const style = {
    transform: CSS.Transform.toString(transform),
    transition,
    opacity: isDragging ? 0.5 : 1,
  };

  const getPriorityColor = (priority: string) => {
    switch (priority) {
      case 'high':
        return 'bg-red-500/10 text-red-700 border-red-500/20';
      case 'medium':
        return 'bg-yellow-500/10 text-yellow-700 border-yellow-500/20';
      case 'low':
        return 'bg-green-500/10 text-green-700 border-green-500/20';
      default:
        return 'bg-gray-500/10 text-gray-700 border-gray-500/20';
    }
  };

  const getTypeIcon = (type?: string) => {
    switch (type) {
      case 'epic':
        return <AlertCircle className="w-3 h-3" />;
      case 'story':
        return <CheckCircle2 className="w-3 h-3" />;
      case 'bug':
        return <AlertCircle className="w-3 h-3 text-red-500" />;
      default:
        return <Circle className="w-3 h-3" />;
    }
  };

  return (
    <div ref={setNodeRef} style={style}>
      <Card 
        className="cursor-pointer hover:shadow-md transition-shadow group"
        onClick={onClick}
      >
        <CardHeader className="p-3 pb-2 flex flex-row items-start gap-2">
          <div
            className="cursor-grab active:cursor-grabbing mt-1 opacity-0 group-hover:opacity-100 transition-opacity"
            {...attributes}
            {...listeners}
          >
            <GripVertical className="w-4 h-4 text-muted-foreground" />
          </div>
          <div className="flex-1 min-w-0">
            <CardTitle className="text-sm font-medium flex items-center gap-2">
              {task.type && getTypeIcon(task.type)}
              <span className="truncate">{task.title}</span>
            </CardTitle>
          </div>
        </CardHeader>
        
        <CardContent className="p-3 pt-0 pl-11 space-y-2">
          {task.description && (
            <p className="text-xs text-muted-foreground line-clamp-2">
              {task.description}
            </p>
          )}

          <div className="flex flex-wrap gap-1">
            <Badge
              variant="outline"
              className={`text-xs ${getPriorityColor(task.priority)}`}
            >
              {task.priority === 'high' && 'Alta'}
              {task.priority === 'medium' && 'Media'}
              {task.priority === 'low' && 'Baja'}
            </Badge>

            {task.sprint && (
              <Badge variant="secondary" className="text-xs">
                {task.sprint}
              </Badge>
            )}

            {task.storyPoints && (
              <Badge variant="outline" className="text-xs">
                {task.storyPoints} pts
              </Badge>
            )}

            {task.labels?.map(label => (
              <Badge key={label} variant="outline" className="text-xs">
                {label}
              </Badge>
            ))}
          </div>

          <div className="flex items-center justify-between">
            {task.epic && (
              <span className="text-xs text-muted-foreground truncate">
                📚 {task.epic}
              </span>
            )}

            {task.assignee && (
              <Avatar className="h-6 w-6 ml-auto">
                <AvatarFallback className="text-xs bg-purple-500/20 text-purple-600">
                  {task.assignee.slice(0, 2).toUpperCase()}
                </AvatarFallback>
              </Avatar>
            )}
          </div>
        </CardContent>
      </Card>
    </div>
  );
}
