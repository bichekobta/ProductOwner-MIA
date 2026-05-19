'use client';

import { useState } from 'react';
import { Filter, X } from 'lucide-react';
import { Button } from '@/components/ui/button';
import { Badge } from '@/components/ui/badge';
import { Popover, PopoverContent, PopoverTrigger } from '@/components/ui/popover';
import { Checkbox } from '@/components/ui/checkbox';
import { Label } from '@/components/ui/label';
import { ScrollArea } from '@/components/ui/scroll-area';
import { Separator } from '@/components/ui/separator';
import { TaskFilters, TaskType, TaskStatus } from '@/types/scrum-types';

interface FilterPanelProps {
  filters: TaskFilters;
  availableSprints: string[];
  availableEpics: string[];
  availableAssignees: string[];
  onFiltersChange: (filters: TaskFilters) => void;
  onClearFilters: () => void;
}

export default function FilterPanel({
  filters,
  availableSprints,
  availableEpics,
  availableAssignees,
  onFiltersChange,
  onClearFilters
}: FilterPanelProps) {
  const [isOpen, setIsOpen] = useState(false);

  const activeFiltersCount = 
    filters.sprints.length + 
    filters.epics.length + 
    filters.types.length + 
    filters.assignees.length + 
    filters.statuses.length;

  const toggleFilter = <K extends keyof TaskFilters>(
    category: K,
    value: TaskFilters[K][number]
  ) => {
    const currentValues = filters[category] as any[];
    const newValues = currentValues.includes(value)
      ? currentValues.filter(v => v !== value)
      : [...currentValues, value];
    
    onFiltersChange({
      ...filters,
      [category]: newValues
    });
  };

  const taskTypes: TaskType[] = ['epic', 'story', 'task', 'bug'];
  const taskStatuses: TaskStatus[] = ['todo', 'in-progress', 'done', 'blocked'];

  const statusLabels: Record<TaskStatus, string> = {
    'todo': 'To Do',
    'in-progress': 'In Progress',
    'done': 'Done',
    'blocked': 'Blocked'
  };

  const typeLabels: Record<TaskType, string> = {
    'epic': 'Épica',
    'story': 'Historia',
    'task': 'Tarea',
    'bug': 'Bug'
  };

  return (
    <div className="flex items-center gap-2">
      <Popover open={isOpen} onOpenChange={setIsOpen}>
        <PopoverTrigger asChild>
          <Button variant="outline" size="sm" className="gap-2">
            <Filter className="w-4 h-4" />
            Filtros
            {activeFiltersCount > 0 && (
              <Badge variant="secondary" className="ml-1 px-1.5 py-0.5 text-xs">
                {activeFiltersCount}
              </Badge>
            )}
          </Button>
        </PopoverTrigger>
        <PopoverContent className="w-80 p-0" align="start">
          <ScrollArea className="h-[400px]">
            <div className="p-4 space-y-4">
              {/* Header */}
              <div className="flex items-center justify-between">
                <h4 className="font-semibold text-sm">Filtros</h4>
                {activeFiltersCount > 0 && (
                  <Button
                    variant="ghost"
                    size="sm"
                    onClick={onClearFilters}
                    className="h-auto p-1 text-xs"
                  >
                    Limpiar todo
                  </Button>
                )}
              </div>

              <Separator />

              {/* Sprints */}
              {availableSprints.length > 0 && (
                <>
                  <div className="space-y-2">
                    <Label className="text-xs font-semibold text-muted-foreground uppercase">
                      Sprint
                    </Label>
                    {availableSprints.map(sprint => (
                      <div key={sprint} className="flex items-center space-x-2">
                        <Checkbox
                          id={`sprint-${sprint}`}
                          checked={filters.sprints.includes(sprint)}
                          onCheckedChange={() => toggleFilter('sprints', sprint)}
                        />
                        <label
                          htmlFor={`sprint-${sprint}`}
                          className="text-sm cursor-pointer flex-1"
                        >
                          {sprint}
                        </label>
                      </div>
                    ))}
                  </div>
                  <Separator />
                </>
              )}

              {/* Épicas */}
              {availableEpics.length > 0 && (
                <>
                  <div className="space-y-2">
                    <Label className="text-xs font-semibold text-muted-foreground uppercase">
                      Épica
                    </Label>
                    {availableEpics.map(epic => (
                      <div key={epic} className="flex items-center space-x-2">
                        <Checkbox
                          id={`epic-${epic}`}
                          checked={filters.epics.includes(epic)}
                          onCheckedChange={() => toggleFilter('epics', epic)}
                        />
                        <label
                          htmlFor={`epic-${epic}`}
                          className="text-sm cursor-pointer flex-1"
                        >
                          {epic}
                        </label>
                      </div>
                    ))}
                  </div>
                  <Separator />
                </>
              )}

              {/* Tipos */}
              <div className="space-y-2">
                <Label className="text-xs font-semibold text-muted-foreground uppercase">
                  Tipo
                </Label>
                {taskTypes.map(type => (
                  <div key={type} className="flex items-center space-x-2">
                    <Checkbox
                      id={`type-${type}`}
                      checked={filters.types.includes(type)}
                      onCheckedChange={() => toggleFilter('types', type)}
                    />
                    <label
                      htmlFor={`type-${type}`}
                      className="text-sm cursor-pointer flex-1"
                    >
                      {typeLabels[type]}
                    </label>
                  </div>
                ))}
              </div>

              <Separator />

              {/* Asignados */}
              {availableAssignees.length > 0 && (
                <>
                  <div className="space-y-2">
                    <Label className="text-xs font-semibold text-muted-foreground uppercase">
                      Asignado a
                    </Label>
                    {availableAssignees.map(assignee => (
                      <div key={assignee} className="flex items-center space-x-2">
                        <Checkbox
                          id={`assignee-${assignee}`}
                          checked={filters.assignees.includes(assignee)}
                          onCheckedChange={() => toggleFilter('assignees', assignee)}
                        />
                        <label
                          htmlFor={`assignee-${assignee}`}
                          className="text-sm cursor-pointer flex-1"
                        >
                          {assignee}
                        </label>
                      </div>
                    ))}
                  </div>
                  <Separator />
                </>
              )}

              {/* Estados */}
              <div className="space-y-2">
                <Label className="text-xs font-semibold text-muted-foreground uppercase">
                  Estado
                </Label>
                {taskStatuses.map(status => (
                  <div key={status} className="flex items-center space-x-2">
                    <Checkbox
                      id={`status-${status}`}
                      checked={filters.statuses.includes(status)}
                      onCheckedChange={() => toggleFilter('statuses', status)}
                    />
                    <label
                      htmlFor={`status-${status}`}
                      className="text-sm cursor-pointer flex-1"
                    >
                      {statusLabels[status]}
                    </label>
                  </div>
                ))}
              </div>
            </div>
          </ScrollArea>
        </PopoverContent>
      </Popover>

      {/* Active Filters Display */}
      {activeFiltersCount > 0 && (
        <div className="flex items-center gap-1 flex-wrap">
          {filters.sprints.map(sprint => (
            <Badge key={sprint} variant="secondary" className="gap-1">
              Sprint: {sprint}
              <X
                className="w-3 h-3 cursor-pointer"
                onClick={() => toggleFilter('sprints', sprint)}
              />
            </Badge>
          ))}
          {filters.epics.map(epic => (
            <Badge key={epic} variant="secondary" className="gap-1">
              Épica: {epic}
              <X
                className="w-3 h-3 cursor-pointer"
                onClick={() => toggleFilter('epics', epic)}
              />
            </Badge>
          ))}
          {filters.types.map(type => (
            <Badge key={type} variant="secondary" className="gap-1">
              {typeLabels[type]}
              <X
                className="w-3 h-3 cursor-pointer"
                onClick={() => toggleFilter('types', type)}
              />
            </Badge>
          ))}
        </div>
      )}
    </div>
  );
}
