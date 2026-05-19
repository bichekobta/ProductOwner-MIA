'use client';

import { useState } from 'react';
import { ChevronRight, ChevronDown, FolderOpen, FileText, CheckSquare, ExternalLink } from 'lucide-react';
import { ScrollArea } from '@/components/ui/scroll-area';
import { Badge } from '@/components/ui/badge';
import { cn } from '@/lib/utils';

interface Epic {
  key?: string;
  name: string;
  description: string;
  acceptance_criteria?: string[];
  labels?: string[];
}

interface Story {
  epic_name?: string;
  title: string;
  description: string;
  acceptance_criteria: string[];
  story_points?: number;
  priority?: 'Low' | 'Medium' | 'High';
  labels?: string[];
  dependencies?: string[];
}

interface Task {
  parent?: string;
  title: string;
  description: string;
  done_when: string[];
  estimate_hours?: number;
  labels?: string[];
}

interface Backlog {
  epics: Epic[];
  stories: Story[];
  tasks: Task[];
}

interface BacklogSidebarProps {
  backlog: Backlog | null;
}

export default function BacklogSidebar({ backlog }: BacklogSidebarProps) {
  const [expandedEpics, setExpandedEpics] = useState<Set<string>>(new Set());
  const [expandedStories, setExpandedStories] = useState<Set<string>>(new Set());

  const epics = backlog?.epics ?? [];
  const stories = backlog?.stories ?? [];
  const tasks = backlog?.tasks ?? [];

  // 🔥 NO mostrar nada si no hay backlog o está vacío
  if (!backlog || epics.length === 0) {
    return null;  // No renderizar nada en lugar de mostrar un mensaje
  }

  const toggleEpic = (epicName: string) => {
    setExpandedEpics(prev => {
      const newSet = new Set(prev);
      if (newSet.has(epicName)) {
        newSet.delete(epicName);
      } else {
        newSet.add(epicName);
      }
      return newSet;
    });
  };

  const toggleStory = (storyTitle: string) => {
    setExpandedStories(prev => {
      const newSet = new Set(prev);
      if (newSet.has(storyTitle)) {
        newSet.delete(storyTitle);
      } else {
        newSet.add(storyTitle);
      }
      return newSet;
    });
  };

  const getStoriesForEpic = (epicName: string): Story[] => {
    return stories.filter(story => story.epic_name === epicName);
  };

  const getTasksForStory = (storyTitle: string): Task[] => {
    return tasks.filter(task => task.parent === storyTitle);
  };

  const getPriorityColor = (priority?: string) => {
    switch (priority) {
      case 'High': return 'bg-red-500/20 text-red-700 dark:text-red-400';
      case 'Medium': return 'bg-yellow-500/20 text-yellow-700 dark:text-yellow-400';
      case 'Low': return 'bg-green-500/20 text-green-700 dark:text-green-400';
      default: return 'bg-gray-500/20 text-gray-700 dark:text-gray-400';
    }
  };

  return (
    <div className="w-80 border-r bg-muted/30 flex flex-col h-full">
      {/* Header */}
      <div className="px-4 py-3 border-b bg-background/50">
        <h3 className="text-sm font-semibold flex items-center gap-2">
          <FolderOpen className="w-4 h-4" />
          Backlog
        </h3>
        <p className="text-xs text-muted-foreground mt-1">
          {epics.length} épicas • {stories.length} historias • {tasks.length} tareas
        </p>
      </div>

      {/* Content */}
      <ScrollArea className="flex-1">
        <div className="p-2 space-y-1">
          {epics.map((epic, epicIndex) => {
            const isEpicExpanded = expandedEpics.has(epic.name);
            const epicStories = getStoriesForEpic(epic.name);

            return (
              <div key={epicIndex} className="rounded-md border bg-background/50">
                {/* Epic Header */}
                <button
                  onClick={() => toggleEpic(epic.name)}
                  className="w-full px-3 py-2 flex items-center gap-2 hover:bg-muted/50 transition-colors text-left"
                >
                  {isEpicExpanded ? (
                    <ChevronDown className="w-4 h-4 text-muted-foreground shrink-0" />
                  ) : (
                    <ChevronRight className="w-4 h-4 text-muted-foreground shrink-0" />
                  )}
                  <FolderOpen className="w-4 h-4 text-yellow-600 shrink-0" />
                  <span className="text-sm font-medium flex-1 truncate">{epic.name}</span>
                  {epic.key && (
                    <Badge variant="outline" className="text-xs shrink-0">
                      {epic.key}
                    </Badge>
                  )}
                </button>

                {/* Epic Description */}
                {isEpicExpanded && epic.description && (
                  <div className="px-3 pb-2 text-xs text-muted-foreground">
                    {epic.description}
                  </div>
                )}

                {/* Stories */}
                {isEpicExpanded && epicStories.length > 0 && (
                  <div className="pl-4 space-y-1 pb-2">
                    {epicStories.map((story, storyIndex) => {
                      const isStoryExpanded = expandedStories.has(story.title);
                      const storyTasks = getTasksForStory(story.title);

                      return (
                        <div key={storyIndex} className="rounded border bg-muted/30">
                          {/* Story Header */}
                          <button
                            onClick={() => toggleStory(story.title)}
                            className="w-full px-2 py-1.5 flex items-center gap-2 hover:bg-muted/50 transition-colors text-left"
                          >
                            {isStoryExpanded ? (
                              <ChevronDown className="w-3 h-3 text-muted-foreground shrink-0" />
                            ) : (
                              <ChevronRight className="w-3 h-3 text-muted-foreground shrink-0" />
                            )}
                            <FileText className="w-3 h-3 text-blue-600 shrink-0" />
                            <span className="text-xs font-medium flex-1 truncate">{story.title}</span>
                            {story.story_points && (
                              <Badge variant="secondary" className="text-xs shrink-0">
                                {story.story_points} SP
                              </Badge>
                            )}
                            {story.priority && (
                              <Badge className={cn("text-xs shrink-0", getPriorityColor(story.priority))}>
                                {story.priority}
                              </Badge>
                            )}
                          </button>

                          {/* Story Description */}
                          {isStoryExpanded && story.description && (
                            <div className="px-2 pb-1.5 text-xs text-muted-foreground">
                              {story.description}
                            </div>
                          )}

                          {/* Tasks */}
                          {isStoryExpanded && storyTasks.length > 0 && (
                            <div className="pl-4 space-y-0.5 pb-1.5">
                              {storyTasks.map((task, taskIndex) => (
                                <div key={taskIndex} className="px-2 py-1 rounded text-xs flex items-start gap-2 hover:bg-muted/30">
                                  <CheckSquare className="w-3 h-3 text-gray-500 shrink-0 mt-0.5" />
                                  <div className="flex-1 min-w-0">
                                    <div className="font-medium">{task.title}</div>
                                    {task.description && (
                                      <div className="text-muted-foreground text-xs mt-0.5">
                                        {task.description}
                                      </div>
                                    )}
                                    {task.estimate_hours && (
                                      <Badge variant="outline" className="text-xs mt-1">
                                        {task.estimate_hours}h
                                      </Badge>
                                    )}
                                  </div>
                                </div>
                              ))}
                            </div>
                          )}
                        </div>
                      );
                    })}
                  </div>
                )}
              </div>
            );
          })}
        </div>
      </ScrollArea>
    </div>
  );
}
