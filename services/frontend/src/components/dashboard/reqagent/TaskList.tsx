'use client';

import { CheckCircle2, Circle, Clock } from 'lucide-react';
import { Card, CardContent } from '@/components/ui/card';
import { Badge } from '@/components/ui/badge';

interface Task {
  id: string;
  title: string;
  description: string;
  status: 'todo' | 'in-progress' | 'done';
  priority: 'low' | 'medium' | 'high';
  assignee: string;
}

export default function TaskList() {
  const tasks: Task[] = [
    {
      id: '1',
      title: 'Diseñar base de datos',
      description: 'Crear esquema de tablas principales',
      status: 'todo',
      priority: 'high',
      assignee: 'Architect',
    },
    {
      id: '2',
      title: 'Setup del proyecto',
      description: 'Configurar Next.js y FastAPI',
      status: 'todo',
      priority: 'medium',
      assignee: 'Developer',
    },
    {
      id: '3',
      title: 'Implementar autenticación',
      description: 'JWT con cookies seguras',
      status: 'in-progress',
      priority: 'high',
      assignee: 'Developer',
    },
    {
      id: '4',
      title: 'Crear componentes UI',
      description: 'Dashboard y sidebar',
      status: 'in-progress',
      priority: 'medium',
      assignee: 'Developer',
    },
    {
      id: '5',
      title: 'Configurar monorepo',
      description: 'Estructura de carpetas',
      status: 'done',
      priority: 'high',
      assignee: 'PMO',
    },
    {
      id: '6',
      title: 'Documentar API',
      description: 'Crear especificación OpenAPI',
      status: 'todo',
      priority: 'low',
      assignee: 'Developer',
    },
  ];

  const getStatusIcon = (status: Task['status']) => {
    switch (status) {
      case 'done':
        return <CheckCircle2 className="w-5 h-5 text-green-500" />;
      case 'in-progress':
        return <Clock className="w-5 h-5 text-yellow-500 animate-pulse" />;
      case 'todo':
        return <Circle className="w-5 h-5 text-muted-foreground" />;
    }
  };

  const getStatusLabel = (status: Task['status']) => {
    switch (status) {
      case 'done':
        return { label: 'Completada', color: 'text-green-400' };
      case 'in-progress':
        return { label: 'En progreso', color: 'text-yellow-400' };
      case 'todo':
        return { label: 'Por hacer', color: 'text-muted-foreground' };
    }
  };

  const getPriorityBadge = (priority: Task['priority']) => {
    switch (priority) {
      case 'high':
        return 'destructive';
      case 'medium':
        return 'secondary';
      case 'low':
        return 'default';
    }
  };

  return (
    <div className="h-full overflow-auto p-6">
      <div className="space-y-3">
        {tasks.map((task) => {
          const statusInfo = getStatusLabel(task.status);
          return (
            <Card key={task.id}>
              <CardContent className="p-4">
                <div className="flex items-start gap-3">
                  <div className="mt-1">{getStatusIcon(task.status)}</div>
                  <div className="flex-1">
                    <div className="flex items-center justify-between mb-2">
                      <h4 className="text-base font-semibold">
                        {task.title}
                      </h4>
                      <span className={`text-xs font-medium ${statusInfo.color}`}>
                        {statusInfo.label}
                      </span>
                    </div>
                    <p className="text-sm text-muted-foreground mb-3">
                      {task.description}
                    </p>
                    <div className="flex items-center gap-4 text-xs">
                      <Badge variant={getPriorityBadge(task.priority)}>
                        Prioridad:{' '}
                        {task.priority === 'high'
                          ? 'Alta'
                          : task.priority === 'medium'
                          ? 'Media'
                          : 'Baja'}
                      </Badge>
                      <span className="text-muted-foreground">
                        Asignado a: <span className="text-primary">{task.assignee}</span>
                      </span>
                    </div>
                  </div>
                </div>
              </CardContent>
            </Card>
          );
        })}
      </div>
    </div>
  );
}
