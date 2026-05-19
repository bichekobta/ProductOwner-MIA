"use client";

import { useEffect, useState } from 'react';
import { Dialog, DialogContent, DialogHeader, DialogTitle, DialogDescription } from '@/components/ui/dialog';
import { CheckCircle2, ArrowRight, Loader2, Sparkles, ExternalLink, BookOpen, CheckSquare } from 'lucide-react';
import { Button } from '@/components/ui/button';
import { AgentType } from '@/types/agent-types';

export interface AtlassianResources {
  confluence?: {
    title?: string;
    url?: string;
  };
  jira?: {
    backlogUrl?: string;
    epicCount?: number;
    storyCount?: number;
    taskCount?: number;
  };
}

interface AgentTransitionModalProps {
  isOpen: boolean;
  fromAgent: AgentType;
  toAgent: AgentType;
  onTransitionComplete: () => void;
  onEmailModalRequest?: () => void; // 🔥 Nueva prop para abrir modal de email
  onAgentSwitch?: (agent: AgentType) => void; // 🔥 Nueva prop para hacer switch durante transición
  resources?: AtlassianResources;
  shouldTransition?: boolean; // 🔥 Flag para indicar si debe hacer transición real
}

const AGENT_NAMES: Record<AgentType, string> = {
  pm: 'Owner (PMO)',
  architect: 'Arquitecto',
  developer: 'Developer',
};

const AGENT_DESCRIPTIONS: Record<AgentType, string> = {
  pm: 'ha completado la recopilación de requerimientos',
  architect: 'ha finalizado el diseño de arquitectura',
  developer: 'ha completado la implementación',
};

export function AgentTransitionModal({
  isOpen,
  fromAgent,
  toAgent,
  onTransitionComplete,
  onEmailModalRequest,
  onAgentSwitch,
  resources,
  shouldTransition = false,
}: AgentTransitionModalProps) {
  const [showTransition, setShowTransition] = useState(false);
  const [isTransitioning, setIsTransitioning] = useState(false);

  useEffect(() => {
    if (isOpen) {
      // Mostrar el modal inmediatamente
      setShowTransition(true);
      setIsTransitioning(false);
    } else {
      setShowTransition(false);
      setIsTransitioning(false);
    }
  }, [isOpen]);

  const handleConfirmTransition = () => {
    // 🔥 Si es architect → developer CON recursos, abrir modal de email PRIMERO  
    if (fromAgent === 'architect' && toAgent === 'developer' && onEmailModalRequest && resources) {
      // Solo llamar email modal si este es el PRIMER modal (con recursos)
      console.log('🎭 [Modal] Opening email modal BEFORE transition');
      onTransitionComplete(); // Cerrar este modal
      onEmailModalRequest(); // Abrir modal de email
      return;
    }
    
    // Para todos los demás casos (PMO normal, architect SIN recursos después del email), hacer transición con animación
    setIsTransitioning(true);
    setTimeout(() => {
      setShowTransition(false);
      setIsTransitioning(false);
      onTransitionComplete();
      
      // 🔥 Si debe hacer transición real, hacer el switch DURANTE la animación
      if (onAgentSwitch) {
        console.log(`🎭 [Modal] Making agent switch during transition: ${toAgent}`);
        onAgentSwitch(toAgent);
      }
    }, 2000);
  };

  if (!isOpen) return null;

  console.log(`🎭 [Modal] RENDERING with:`, {
    fromAgent,
    toAgent,
    resources,
    hasConfluence: !!resources?.confluence,
    hasJira: !!resources?.jira,
  });

  // Determinar qué recursos mostrar según la transición
  const showConfluence = resources?.confluence && (fromAgent === 'pm' || fromAgent === 'architect');
  const showJira = resources?.jira && fromAgent === 'pm'; // Solo para PMO -> Architect
  
  console.log(`🎭 [Modal] Show conditions:`, {
    showConfluence,
    showJira,
    confluenceUrl: resources?.confluence?.url,
    jiraUrl: resources?.jira?.backlogUrl,
  });

  return (
    <Dialog open={isOpen} onOpenChange={() => {}}>
      <DialogContent className="sm:max-w-md [&>button]:hidden" onInteractOutside={(e) => e.preventDefault()}>
        <DialogHeader>
          <DialogTitle className="flex items-center gap-2 text-lg">
            <CheckCircle2 className="w-5 h-5 text-green-600 animate-in fade-in-0 zoom-in-95 duration-300" />
            <span>Fase Completada</span>
          </DialogTitle>
          <DialogDescription className="pt-4">
            <div className="space-y-4">
              <div className="flex items-start gap-3 p-3 rounded-lg bg-muted/50">
                <Sparkles className="w-4 h-4 mt-0.5 text-primary flex-shrink-0" />
                <p className="text-sm text-foreground leading-relaxed">
                  El agente <strong className="text-primary">{AGENT_NAMES[fromAgent]}</strong>{' '}
                  {AGENT_DESCRIPTIONS[fromAgent]}.
                </p>
              </div>
              
              {!isTransitioning ? (
                <div className="space-y-4">
                  {/* Mostrar recursos de Atlassian */}
                  {(showConfluence || showJira) && (
                    <div className="space-y-3 p-3 rounded-lg bg-blue-50 border border-blue-200">
                      <p className="text-xs font-semibold text-blue-900 uppercase tracking-wide">
                        📚 Documentación y Backlog Creados
                      </p>
                      
                      {/* Confluence */}
                      {showConfluence && resources.confluence?.url && (
                        <a
                          href={resources.confluence.url}
                          target="_blank"
                          rel="noopener noreferrer"
                          className="flex items-start gap-3 p-2 rounded bg-white hover:bg-blue-50 transition-colors"
                        >
                          <BookOpen className="w-4 h-4 text-blue-600 flex-shrink-0 mt-0.5" />
                          <div className="flex-1 min-w-0">
                            <p className="text-sm font-medium text-blue-900 break-words">
                              Confluence: {resources.confluence.title || 'Documento de requisitos'}
                            </p>
                            <p className="text-xs text-blue-700 hover:underline break-words">
                              Ver documento en Confluence →
                            </p>
                          </div>
                          <ExternalLink className="w-4 h-4 text-blue-600 flex-shrink-0 mt-0.5" />
                        </a>
                      )}
                      
                      {/* Jira */}
                      {showJira && resources.jira?.backlogUrl && (
                        <a
                          href={resources.jira.backlogUrl}
                          target="_blank"
                          rel="noopener noreferrer"
                          className="flex items-start gap-3 p-2 rounded bg-white hover:bg-blue-50 transition-colors"
                        >
                          <CheckSquare className="w-4 h-4 text-blue-600 flex-shrink-0 mt-0.5" />
                          <div className="flex-1 min-w-0">
                            <p className="text-sm font-medium text-blue-900">
                              Jira: Estructura completa creada
                            </p>
                            <div className="text-xs text-blue-700 space-y-0.5 mt-1">
                              {resources.jira.epicCount !== undefined && (
                                <p>• {resources.jira.epicCount} épicas</p>
                              )}
                              {resources.jira.storyCount !== undefined && (
                                <p>• {resources.jira.storyCount} historias de usuario</p>
                              )}
                              {resources.jira.taskCount !== undefined && (
                                <p>• {resources.jira.taskCount} subtareas técnicas</p>
                              )}
                            </div>
                            <p className="text-xs text-blue-700 hover:underline mt-2">
                              Ver backlog en Jira →
                            </p>
                          </div>
                          <ExternalLink className="w-4 h-4 text-blue-600 flex-shrink-0 mt-0.5" />
                        </a>
                      )}
                    </div>
                  )}
                  
                  <div className="flex items-center gap-2 text-sm font-medium text-primary py-2">
                    <span className="animate-in fade-in-0 slide-in-from-bottom-2 duration-500">
                      Fase completada del PO. Puedes cerrar este mensaje.
                    </span>
                  </div>
                  
                  <div className="flex gap-3">
                    <Button
                      onClick={onTransitionComplete}
                      className="flex-1 bg-primary hover:bg-primary/90"
                      disabled={isTransitioning}
                    >
                      Cerrar
                    </Button>
                  </div>
                </div>
              ) : (
                <div className="space-y-3">
                  <div className="flex items-center gap-2 text-sm font-medium text-primary">
                    <Loader2 className="w-4 h-4 animate-spin" />
                    <span className="animate-pulse">Redirigiendo al agente {AGENT_NAMES[toAgent]}...</span>
                  </div>
                  
                  <div className="flex items-center justify-center gap-3 pt-2 px-4 py-3 rounded-lg bg-primary/5 border border-primary/20">
                    <span className="text-xs font-medium text-muted-foreground">{AGENT_NAMES[fromAgent]}</span>
                    <ArrowRight className="w-4 h-4 text-primary animate-pulse" />
                    <span className="text-xs font-semibold text-primary">{AGENT_NAMES[toAgent]}</span>
                  </div>
                </div>
              )}
            </div>
          </DialogDescription>
        </DialogHeader>
      </DialogContent>
    </Dialog>
  );
}

