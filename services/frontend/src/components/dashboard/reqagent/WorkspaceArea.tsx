'use client';

import { AgentType, VisualFeedback, AgentStatus, DeveloperWorkspaceData } from '@/types/agent-types';
import PMOWorkspace from '@/components/dashboard/reqagent/PMOWorkspace';
import PMOBacklogPreview from '@/components/dashboard/reqagent/PMOBacklogPreview';
import ArchitectWorkspace from '@/components/dashboard/reqagent/ArchitectWorkspace';
import DeveloperWorkspace from '@/components/dashboard/reqagent/DeveloperWorkspace';
import { ClipboardList, Network } from 'lucide-react';
import { ArchitectDiagrams } from '@/hooks/useMermaidDiagrams';

interface OwnerDiagram {
  functional?: string;
  metadata?: any;
}

interface WorkspaceAreaProps {
  activeAgent: AgentType;
  visualFeedback?: VisualFeedback | null;
  backlog?: any;
  showBacklog?: boolean;
  ownerDiagram?: OwnerDiagram | null;
  architectDiagrams?: ArchitectDiagrams | null;
  agentStatus?: AgentStatus | null;
  developerWorkspace?: DeveloperWorkspaceData | null;
  projectId?: string | null;
}

export default function WorkspaceArea({
  activeAgent,
  visualFeedback,
  backlog,
  showBacklog,
  ownerDiagram,
  architectDiagrams,
  agentStatus,
  developerWorkspace,
  projectId
}: WorkspaceAreaProps) {
  // 🔥 Debug: Log del estado actual
  if (activeAgent === 'architect') {
    const isSpinnerActive = agentStatus?.isSpinnerDiagrams === true;
    console.log(`🔍 [WorkspaceArea] Render check | activeAgent=${activeAgent} | agentStatus=${JSON.stringify(agentStatus)} | status=${agentStatus?.status} | isSpinnerDiagrams=${isSpinnerActive}`);
  }
  
  // 🔥 Lógica para PMO:
  // - Si NO hay backlog: mostrar placeholder
  // - Si hay backlog: mostrar PMOWorkspace con botones Backlog/Kanban
  // Los botones solo aparecen cuando hay backlog disponible
  
  // PMO: mostrar placeholder solo si NO hay backlog
  if (activeAgent === 'pm' && !backlog) {
    const config = {
      icon: ClipboardList,
      title: 'PO - Conversación Activa',
      description: 'Continúa la conversación en el panel de chat',
      color: 'text-yellow-500',
      gradientColor: 'yellow'
    };
    const Icon = config.icon;

    return (
      <div className="h-full w-full flex items-center justify-center bg-background">
        <div className="max-w-2xl text-center space-y-6 px-8">
          <div className="flex justify-center">
            <div className={`w-24 h-24 rounded-full bg-gradient-to-br from-${config.gradientColor}-500/20 to-${config.gradientColor}-600/20 flex items-center justify-center`}>
              <Icon className={`w-12 h-12 ${config.color}`} />
            </div>
          </div>
          
          <div className="space-y-3">
            <h2 className="text-3xl font-bold text-foreground">
              {config.title}
            </h2>
            <p className="text-lg text-muted-foreground leading-relaxed">
              {config.description}
            </p>
          </div>
        </div>
      </div>
    );
  }
  
  // 🔥 PRIORIDAD 1: Mostrar spinner cuando el architect está generando diagramas
  // Esto debe tener prioridad sobre cualquier otro placeholder
  // NOTA: Este spinner ya no se muestra aquí porque ahora está en el overlay a nivel de página
  // Pero lo mantenemos como fallback por si acaso
  
  // 🔥 PRIORIDAD 2: Architect - Mostrar placeholder cuando NO hay diagramas reales
  // Similar al placeholder de PMO, pero específico para Architect
  if (activeAgent === 'architect') {
    // Verificar si hay diagramas reales (no mock)
    const hasRealDiagrams = architectDiagrams && (
      architectDiagrams.architecture ||
      architectDiagrams.database ||
      architectDiagrams.sequence ||
      architectDiagrams.components
    );
    
    // Si NO hay diagramas reales, mostrar placeholder
    if (!hasRealDiagrams) {
      const config = {
        icon: Network,
        title: 'Architect - Diseño de Arquitectura',
        description: 'Especializado en diseño de arquitectura de software. Ayudo a definir estructuras, patrones y diagramas técnicos para tu proyecto.',
        color: 'text-green-500',
        gradientColor: 'green'
      };
      const Icon = config.icon;

      return (
        <div className="h-full w-full flex items-center justify-center bg-background">
          <div className="max-w-2xl text-center space-y-6 px-8">
            <div className="flex justify-center">
              <div className={`w-24 h-24 rounded-full bg-gradient-to-br from-${config.gradientColor}-500/20 to-${config.gradientColor}-600/20 flex items-center justify-center`}>
                <Icon className={`w-12 h-12 ${config.color}`} />
              </div>
            </div>
            
            <div className="space-y-3">
              <h2 className="text-3xl font-bold text-foreground">
                {config.title}
              </h2>
              <p className="text-lg text-muted-foreground leading-relaxed">
                {config.description}
              </p>
            </div>
            
            <div className="pt-4">
              <p className="text-sm text-muted-foreground">
                Continúa la conversación en el panel de chat para comenzar a diseñar la arquitectura de tu proyecto.
              </p>
            </div>
          </div>
        </div>
      );
    }
  }

  // 🔥 Developer: El DeveloperWorkspace maneja su propio estado (spinner o workspace)
  // No necesitamos placeholder aquí porque DeveloperWorkspace lo maneja internamente

  // Renderizar el workspace correspondiente
  // Solo mostrar ArchitectWorkspace si hay diagramas reales
  return (
    <div className="h-full bg-background">
      {/* PMO: siempre mostrar PMOWorkspace cuando hay backlog, incluye diagrama funcional como pestaña */}
      {activeAgent === 'pm' && backlog && (
        <PMOWorkspace 
          backlog={backlog} 
          ownerDiagram={ownerDiagram}
        />
      )}
      
      {/* Architect: mostrar diagramas si están disponibles */}
      {activeAgent === 'architect' && architectDiagrams && (
        architectDiagrams.architecture ||
        architectDiagrams.database ||
        architectDiagrams.sequence ||
        architectDiagrams.components
      ) && <ArchitectWorkspace diagrams={architectDiagrams} />}
      
      {/* Developer: mostrar workspace */}
      {activeAgent === 'developer' && (
        <DeveloperWorkspace 
          agentStatus={agentStatus} 
          workspaceData={developerWorkspace}
          projectId={projectId}
        />
      )}
    </div>
  );
}
