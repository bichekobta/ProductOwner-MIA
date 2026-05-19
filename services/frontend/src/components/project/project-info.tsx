"use client";

import { useProjectStore } from "@/store/project-store";
import { FolderOpen, Calendar, FileText } from "lucide-react";

export function ProjectInfo() {
  const { currentProject } = useProjectStore();

  if (!currentProject) {
    return null;
  }

  const formatDate = (date: Date | string) => {
    const dateObj = typeof date === 'string' ? new Date(date) : date;
    return new Intl.DateTimeFormat('es-ES', {
      year: 'numeric',
      month: 'short',
      day: 'numeric',
    }).format(dateObj);
  };

  return (
    <div className="bg-muted/30 border border-border rounded-lg p-4 space-y-3">
      <div className="flex items-center gap-2">
        <FolderOpen className="h-4 w-4 text-primary" />
        <h3 className="font-semibold text-foreground">{currentProject.name}</h3>
      </div>
      
      {currentProject.description && (
        <p className="text-sm text-muted-foreground">
          {currentProject.description}
        </p>
      )}
      
      <div className="flex items-center gap-4 text-xs text-muted-foreground">
        <div className="flex items-center gap-1">
          <Calendar className="h-3 w-3" />
          <span>Creado: {formatDate(currentProject.createdAt)}</span>
        </div>
        <div className="flex items-center gap-1">
          <FileText className="h-3 w-3" />
          <span className="capitalize">{currentProject.status}</span>
        </div>
      </div>
    </div>
  );
}
