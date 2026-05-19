'use client';

import { useState } from 'react';
import { Button } from '@/components/ui/button';
import MermaidViewer from '@/components/ui/MermaidViewer';
import DiagramZoomModal from './DiagramZoomModal';
import { ZoomIn, Workflow } from 'lucide-react';

interface OwnerDiagram {
  functional?: string;
  metadata?: any;
}

interface OwnerWorkspaceProps {
  diagram?: OwnerDiagram | null;
}

export default function OwnerWorkspace({ diagram: realDiagram }: OwnerWorkspaceProps) {
  const [isZoomModalOpen, setIsZoomModalOpen] = useState(false);
  
  // Verificar si hay diagrama disponible
  const functionalDiagram = realDiagram?.functional;

  // Si no hay diagrama disponible, mostrar placeholder
  if (!functionalDiagram) {
    return (
      <div className="h-full w-full flex items-center justify-center bg-background">
        <div className="max-w-2xl text-center space-y-6 px-8">
          <div className="flex justify-center">
            <div className="w-24 h-24 rounded-full bg-gradient-to-br from-yellow-500/20 to-yellow-600/20 flex items-center justify-center">
              <Workflow className="w-12 h-12 text-yellow-500" />
            </div>
          </div>
          
          <div className="space-y-3">
            <h2 className="text-3xl font-bold text-foreground">
              En espera del contexto de negocio
            </h2>
            <p className="text-lg text-muted-foreground leading-relaxed">
              El diagrama funcional se generará automáticamente una vez que el Owner Agent recopile el contexto completo del proyecto.
            </p>
          </div>
          
          <div className="pt-4">
            <p className="text-sm text-muted-foreground">
              Continúa la conversación en el panel de chat para definir el contexto de negocio y el backlog del proyecto.
            </p>
          </div>
        </div>
      </div>
    );
  }

  return (
    <div className="flex flex-col h-full">
      {/* Visor de diagrama */}
      <div className="flex-1 overflow-auto p-4 relative">
        <div className="relative w-full h-full">
          {/* Botón de ampliar - Posicionado en la esquina superior derecha */}
          <Button
            variant="outline"
            size="sm"
            onClick={() => setIsZoomModalOpen(true)}
            className="absolute top-2 right-2 z-10 bg-background/90 backdrop-blur-sm hover:bg-background shadow-lg"
            title="Ampliar diagrama"
          >
            <ZoomIn className="w-4 h-4 mr-2" />
            Ampliar
          </Button>
          
          {/* Diagrama */}
          <div className="w-full h-full">
            <MermaidViewer code={functionalDiagram} />
          </div>
        </div>
      </div>
      
      {/* Modal de zoom */}
      <DiagramZoomModal
        isOpen={isZoomModalOpen}
        onClose={() => setIsZoomModalOpen(false)}
        diagramCode={functionalDiagram}
        diagramTitle="Diagrama Funcional del Proyecto"
      />
    </div>
  );
}

