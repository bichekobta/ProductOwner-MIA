'use client';

import { /* Brain, */ Settings } from 'lucide-react';
import { Button } from '@/components/ui/button';

interface WorkspaceHeaderProps {
  projectId: string;
  projectName?: string;
  onOpenBrain: () => void;
}

export default function WorkspaceHeader({
  projectId,
  projectName = 'Proyecto sin nombre',
  onOpenBrain
}: WorkspaceHeaderProps) {
  return (
    <div className="flex items-center justify-between px-6 py-4 border-b border-border bg-card">
      {/* Información del Proyecto */}
      <div className="flex flex-col gap-1">
        <h1 className="text-2xl font-bold text-foreground">
          Sistema de Gestión Empresarial
        </h1>
        <p className="text-sm text-muted-foreground">
          Espacio de Trabajo Colaborativo
        </p>
      </div>

      {/* Acciones */}
      <div className="flex items-center gap-3">
        {/* <Button
          onClick={onOpenBrain}
          variant="default"
          className="bg-purple-600 hover:bg-purple-700 text-white font-medium px-6 py-2 rounded-lg transition-all duration-200 shadow-lg hover:shadow-xl"
        >
          <Brain className="w-5 h-5 mr-2" />
          Cerebro del Proyecto
        </Button> */}

        <Button
          variant="ghost"
          size="icon"
          className="text-muted-foreground hover:text-foreground"
        >
          <Settings className="w-5 h-5" />
        </Button>
      </div>
    </div>
  );
}
