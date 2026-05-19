"use client";

import { useState } from "react";
import { useRouter } from "next/navigation";
import { Button } from "@/components/ui/button";
import { useProjectStore } from "@/store/project-store";
import { CreateProjectDialog } from "./create-project-dialog";
import { 
  ChevronDown, 
  FolderOpen, 
  Plus, 
  Check 
} from "lucide-react";
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuSeparator,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu";

export function ProjectSelector() {
  const [isCreateDialogOpen, setIsCreateDialogOpen] = useState(false);
  const { projects, currentProject, setCurrentProject } = useProjectStore();
  const router = useRouter();

  const handleProjectSelect = (projectId: string) => {
    const project = projects.find(p => p.id === projectId);
    if (project) {
      setCurrentProject(project);
      router.push(`/dashboard/reqagent?project=${projectId}`);
    }
  };

  const handleCreateProject = () => {
    setIsCreateDialogOpen(true);
  };

  if (projects.length === 0) {
    return (
      <>
        <div className="flex items-center gap-2 p-3 bg-muted/30 border border-border rounded-lg">
          <FolderOpen className="h-4 w-4 text-muted-foreground" />
          <span className="text-sm text-muted-foreground">
            No hay proyectos creados
          </span>
          <Button
            variant="outline"
            size="sm"
            onClick={handleCreateProject}
            className="ml-auto"
          >
            <Plus className="h-3 w-3 mr-1" />
            Crear
          </Button>
        </div>
        
        <CreateProjectDialog 
          isOpen={isCreateDialogOpen} 
          onClose={() => setIsCreateDialogOpen(false)} 
        />
      </>
    );
  }

  return (
    <>
      <DropdownMenu>
        <DropdownMenuTrigger asChild>
          <Button
            variant="outline"
            className="w-full justify-between text-left font-normal"
          >
            <div className="flex items-center gap-2 min-w-0">
              <FolderOpen className="h-4 w-4 text-muted-foreground shrink-0" />
              <span className="truncate">
                {currentProject ? currentProject.name : "Seleccionar proyecto"}
              </span>
            </div>
            <ChevronDown className="h-4 w-4 text-muted-foreground shrink-0" />
          </Button>
        </DropdownMenuTrigger>
        <DropdownMenuContent className="w-64" align="start">
          {projects.map((project) => (
            <DropdownMenuItem
              key={project.id}
              onClick={() => handleProjectSelect(project.id)}
              className="flex items-center justify-between"
            >
              <div className="flex items-center gap-2 min-w-0">
                <FolderOpen className="h-4 w-4 text-muted-foreground shrink-0" />
                <div className="min-w-0 flex-1">
                  <div className="truncate font-medium">{project.name}</div>
                  {project.description && (
                    <div className="truncate text-xs text-muted-foreground">
                      {project.description}
                    </div>
                  )}
                </div>
              </div>
              {currentProject?.id === project.id && (
                <Check className="h-4 w-4 text-primary shrink-0" />
              )}
            </DropdownMenuItem>
          ))}
          <DropdownMenuSeparator />
          <DropdownMenuItem onClick={handleCreateProject}>
            <Plus className="h-4 w-4 text-muted-foreground mr-2" />
            Crear nuevo proyecto
          </DropdownMenuItem>
        </DropdownMenuContent>
      </DropdownMenu>
      
      <CreateProjectDialog 
        isOpen={isCreateDialogOpen} 
        onClose={() => setIsCreateDialogOpen(false)} 
      />
    </>
  );
}
