'use client';

import { useState, useEffect, useMemo } from 'react';
import { FileText, LayoutGrid, ListTodo, Workflow } from 'lucide-react';
import KanbanBoard from './KanbanBoard';
import PMOBacklogPreview from './PMOBacklogPreview';
import { KanbanSkeleton } from '@/components/ui/LoadingSkeleton';
import { Button } from '@/components/ui/button';
import PMOContextView from './PMOContextView';
import OwnerWorkspace from './OwnerWorkspace';

type PMOView = 'context' | 'backlog' | 'kanban' | 'functional';

interface OwnerDiagram {
  functional?: string;
  metadata?: any;
}

interface PMOWorkspaceProps {
  backlog?: any;
  ownerDiagram?: OwnerDiagram | null;
}

export default function PMOWorkspace({ backlog, ownerDiagram }: PMOWorkspaceProps) {
  const [activeView, setActiveView] = useState<PMOView>('context');
  const [isLoading, setIsLoading] = useState(true);
  const [hasUserSelectedView, setHasUserSelectedView] = useState(false);

  const hasBacklogItems = useMemo(() => {
    return Array.isArray(backlog?.epics) && backlog.epics.length > 0;
  }, [backlog]);

  const hasFunctionalDiagram = useMemo(() => {
    return !!ownerDiagram?.functional;
  }, [ownerDiagram]);

  // Ajustar la vista automáticamente mientras el usuario no haya elegido manualmente
  useEffect(() => {
    if (!backlog) {
      setHasUserSelectedView(false);
      setActiveView('context');
      return;
    }

    if (hasUserSelectedView) {
      return;
    }

    const desiredView: PMOView = hasBacklogItems ? 'backlog' : 'context';
    setActiveView((current) => (current === desiredView ? current : desiredView));
  }, [backlog, hasBacklogItems, hasUserSelectedView]);

  // Simular carga de datos
  useEffect(() => {
    setIsLoading(true);
    const timer = setTimeout(() => {
      setIsLoading(false);
    }, 800);
    return () => clearTimeout(timer);
  }, [activeView]);

  const views = [
    { id: 'context' as PMOView, label: 'Contexto', icon: FileText },
    { id: 'backlog' as PMOView, label: 'Backlog', icon: ListTodo },
    { id: 'kanban' as PMOView, label: 'Kanban', icon: LayoutGrid },
    { id: 'functional' as PMOView, label: 'Diagrama Funcional', icon: Workflow },
  ];

  return (
    <div className="flex h-full">
      {/* Contenido principal */}
      <div className="flex-1 flex flex-col h-full min-h-0">
        {/* Header con botones Backlog/Kanban */}
        <div className="flex items-center gap-2 px-4 py-2 border-b bg-background shrink-0">
          {views.map((view) => {
            const Icon = view.icon;
            const isActive = activeView === view.id;
            return (
              <Button
                key={view.id}
                variant={isActive ? 'default' : 'ghost'}
                size="sm"
                onClick={() => {
                  setActiveView(view.id);
                  setHasUserSelectedView(true);
                }}
                className="gap-2"
              >
                <Icon className="w-4 h-4" />
                {view.label}
              </Button>
            );
          })}
        </div>

        {/* Vista activa - Sin overflow-hidden para permitir que ScrollArea funcione */}
        <div className="flex-1 min-h-0">
          {isLoading ? (
            <div className="p-4">
              <KanbanSkeleton />
            </div>
          ) : (
            <>
              {activeView === 'context' && (
                backlog ? (
                  <div className="h-full">
                    <PMOContextView backlog={backlog} />
                  </div>
                ) : (
                  <div className="h-full w-full flex items-center justify-center bg-background">
                    <div className="max-w-2xl text-center space-y-6 px-8">
                      <div className="flex justify-center">
                        <div className="w-24 h-24 rounded-full bg-gradient-to-br from-yellow-500/20 to-yellow-600/20 flex items-center justify-center">
                          <FileText className="w-12 h-12 text-yellow-500" />
                        </div>
                      </div>
                      <div className="space-y-3">
                        <h2 className="text-3xl font-bold text-foreground">
                          Contexto del negocio
                        </h2>
                        <p className="text-lg text-muted-foreground leading-relaxed">
                          Comparte detalles del objetivo, usuarios y métricas para que el PMO construya el contexto del proyecto.
                        </p>
                      </div>
                    </div>
                  </div>
                )
              )}
              {activeView === 'backlog' && (
                backlog ? (
                  <div className="h-full">
                    <PMOBacklogPreview backlog={backlog} />
                  </div>
                ) : (
                  <div className="h-full w-full flex items-center justify-center bg-background">
                    <div className="max-w-2xl text-center space-y-6 px-8">
                      <div className="flex justify-center">
                        <div className="w-24 h-24 rounded-full bg-gradient-to-br from-yellow-500/20 to-yellow-600/20 flex items-center justify-center">
                          <ListTodo className="w-12 h-12 text-yellow-500" />
                        </div>
                      </div>
                      <div className="space-y-3">
                        <h2 className="text-3xl font-bold text-foreground">
                          PO - Conversación Activa
                        </h2>
                        <p className="text-lg text-muted-foreground leading-relaxed">
                          Continúa la conversación en el panel de chat para generar el backlog del proyecto.
                        </p>
                      </div>
                    </div>
                  </div>
                )
              )}
              {activeView === 'kanban' && (
                <div className="h-full">
                  <KanbanBoard backlog={backlog} />
                </div>
              )}
              {activeView === 'functional' && (
                <div className="h-full">
                  <OwnerWorkspace diagram={ownerDiagram} />
                </div>
              )}
            </>
          )}
        </div>
      </div>
    </div>
  );
}
