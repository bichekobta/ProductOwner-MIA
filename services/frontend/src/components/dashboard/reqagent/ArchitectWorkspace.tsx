'use client';

import { useState, useEffect } from 'react';
import MermaidViewer from '@/components/ui/MermaidViewer';
import { Workflow, Database, GitBranch, Component, ZoomIn } from 'lucide-react';
import { ArchitectDiagrams } from '@/hooks/useMermaidDiagrams';
import { Button } from '@/components/ui/button';
import DiagramZoomModal from './DiagramZoomModal';

type DiagramType = 'architecture' | 'database' | 'sequence' | 'component';

interface ArchitectWorkspaceProps {
  diagrams?: ArchitectDiagrams | null;
}

export default function ArchitectWorkspace({ diagrams: realDiagrams }: ArchitectWorkspaceProps) {
  const [activeDiagram, setActiveDiagram] = useState<DiagramType>('architecture');
  const [isZoomModalOpen, setIsZoomModalOpen] = useState(false);
  
  // 🔥 CORRECCIÓN: Solo usar diagramas reales, NO mocks
  // Verificar qué diagramas están disponibles
  const availableDiagrams = realDiagrams ? {
    architecture: realDiagrams.architecture,
    database: realDiagrams.database,
    sequence: realDiagrams.sequence,
    component: realDiagrams.components,
  } : null;
  
  // Mapeo de títulos para el modal
  const diagramTitles: Record<DiagramType, string> = {
    architecture: 'Diagrama de Arquitectura',
    database: 'Diagrama de Base de Datos',
    sequence: 'Diagrama de Secuencia',
    component: 'Diagrama de Componentes',
  };

  // Solo mostrar tabs para diagramas que realmente existen
  const views = [
    { id: 'architecture' as DiagramType, label: 'Arquitectura', icon: Workflow },
    { id: 'database' as DiagramType, label: 'Base de Datos', icon: Database },
    { id: 'sequence' as DiagramType, label: 'Secuencia', icon: GitBranch },
    { id: 'component' as DiagramType, label: 'Componentes', icon: Component },
  ].filter(view => {
    // Solo incluir el view si el diagrama correspondiente existe
    if (!availableDiagrams) return false;
    switch (view.id) {
      case 'architecture':
        return !!availableDiagrams.architecture;
      case 'database':
        return !!availableDiagrams.database;
      case 'sequence':
        return !!availableDiagrams.sequence;
      case 'component':
        return !!availableDiagrams.component;
      default:
        return false;
    }
  });

  // Si no hay diagramas disponibles, no renderizar nada (esto no debería pasar porque WorkspaceArea ya lo maneja)
  if (!availableDiagrams || views.length === 0) {
    return null;
  }

  // 🔥 Asegurar que el diagrama activo existe, si no, cambiar al primero disponible
  useEffect(() => {
    const currentDiagramExists = availableDiagrams[activeDiagram];
    if (!currentDiagramExists && views.length > 0) {
      setActiveDiagram(views[0].id);
    }
  }, [availableDiagrams, activeDiagram, views]);

  // Obtener el código del diagrama activo
  const activeDiagramCode = availableDiagrams[activeDiagram] || '';

  return (
    <div className="flex flex-col h-full">
      {/* Selector de diagramas - Solo mostrar tabs para diagramas que existen */}
      <div className="flex items-center gap-2 px-4 py-2 border-b bg-background shrink-0">
        {views.map((view) => {
          const Icon = view.icon;
          const isActive = activeDiagram === view.id;
          return (
            <Button
              key={view.id}
              variant={isActive ? 'default' : 'ghost'}
              size="sm"
              onClick={() => setActiveDiagram(view.id)}
              className="gap-2"
            >
              <Icon className="w-4 h-4" />
              {view.label}
            </Button>
          );
        })}
      </div>

      {/* Visor de diagrama */}
      <div className="flex-1 overflow-auto p-4 relative">
        {activeDiagramCode ? (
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
              <MermaidViewer code={activeDiagramCode} />
            </div>
          </div>
        ) : (
          <div className="flex items-center justify-center h-full text-muted-foreground">
            No hay diagrama disponible
          </div>
        )}
      </div>
      
      {/* Modal de zoom */}
      {activeDiagramCode && (
        <DiagramZoomModal
          isOpen={isZoomModalOpen}
          onClose={() => setIsZoomModalOpen(false)}
          diagramCode={activeDiagramCode}
          diagramTitle={diagramTitles[activeDiagram]}
        />
      )}
    </div>
  );
}
