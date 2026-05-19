'use client';

import { useEffect, useMemo, useState } from 'react';
import { Code2, AlertCircle, RefreshCw, Github, ExternalLink, GitBranch, GitPullRequest } from 'lucide-react';
import FileExplorer from '@/components/dashboard/reqagent/FileExplorer';
import CodeViewer from '@/components/dashboard/reqagent/CodeViewer';
import DeveloperProgressAvatar from '@/components/dashboard/reqagent/DeveloperProgressAvatar';
import { Button } from '@/components/ui/button';
import type {
  AgentStatus,
  AgentStatusType,
  DeveloperWorkspaceData,
  WorkspaceTreeNode,
  WorkspaceUploadFile,
} from '@/types/agent-types';

interface DeveloperWorkspaceProps {
  agentStatus?: AgentStatus | null;
  workspaceData?: DeveloperWorkspaceData | null;
  projectId?: string | null;
}

const PROCESS_PHASES = [
  {
    key: 'retrieval',
    title: 'Contexto y requerimientos',
    description:
      'Reuniendo documentos, diagramas y fuentes para preparar el entorno de trabajo.',
    badge: 'Contexto',
    spinnerClass: 'border-blue-500/20 border-t-blue-500',
    accentClass: 'text-blue-500',
    pillClass: 'bg-blue-500/15 text-blue-600',
    timelineLabel: 'Contexto',
  },
  {
    key: 'composer',
    title: 'Plan de implementación',
    description:
      'Sintetizando requisitos y diseñando el plan detallado de ejecución.',
    badge: 'Plan',
    spinnerClass: 'border-cyan-500/20 border-t-cyan-500',
    accentClass: 'text-cyan-500',
    pillClass: 'bg-cyan-500/15 text-cyan-600',
    timelineLabel: 'Plan',
  },
  {
    key: 'coder',
    title: 'Construcción de entregables',
    description:
      'Generando código y artefactos en iteraciones hasta completar el alcance.',
    badge: 'Código',
    spinnerClass: 'border-purple-500/20 border-t-purple-500',
    accentClass: 'text-purple-500',
    pillClass: 'bg-purple-500/15 text-purple-600',
    timelineLabel: 'Código',
  },
  {
    key: 'validator',
    title: 'Validación y ajustes',
    description:
      'Revisando completitud, corrigiendo faltantes y preparando el paquete final.',
    badge: 'Validación',
    spinnerClass: 'border-amber-500/20 border-t-amber-500',
    accentClass: 'text-amber-500',
    pillClass: 'bg-amber-500/15 text-amber-600',
    timelineLabel: 'Validación',
  },
  {
    key: 'finalizer',
    title: 'Entrega y publicación',
    description:
      'Empaquetando resultados, subiendo entregables y generando documentación.',
    badge: 'Entrega',
    spinnerClass: 'border-emerald-500/20 border-t-emerald-500',
    accentClass: 'text-emerald-500',
    pillClass: 'bg-emerald-500/15 text-emerald-600',
    timelineLabel: 'Entrega',
  },
] as const;

type PhaseKey = (typeof PROCESS_PHASES)[number]['key'];

function findFirstFile(node?: WorkspaceTreeNode | null): string | null {
  if (!node) {
    return null;
  }
  if (node.type === 'file') {
    return node.path;
  }
  for (const child of node.children || []) {
    const match = findFirstFile(child);
    if (match) {
      return match;
    }
  }
  return null;
}

export default function DeveloperWorkspace({ agentStatus, workspaceData, projectId }: DeveloperWorkspaceProps) {
  const [selectedFile, setSelectedFile] = useState<string | null>(null);
  const [stageIndex, setStageIndex] = useState(0);

  const currentStatus = agentStatus?.status;
  const totalFiles = workspaceData?.snapshot?.stats?.total_files ?? 0;
  const hasGeneratedCode = totalFiles > 0;

  // Obtener información de progreso del developer
  const developerProgress = agentStatus?.developerProgress;
  const currentPhase = developerProgress?.currentPhase;
  const currentItem = developerProgress?.currentItem;
  const totalItems = developerProgress?.totalItems;
  const currentItemTitle = developerProgress?.currentItemTitle;
  const phasesSeen = developerProgress?.phasesSeen;
  const phasesCompleted = developerProgress?.phasesCompleted ?? [];

  useEffect(() => {
    if (!workspaceData?.snapshot?.tree) {
      setSelectedFile(null);
      return;
    }
    const firstFile = findFirstFile(workspaceData.snapshot.tree);
    if (firstFile) {
      setSelectedFile(firstFile);
    }
  }, [workspaceData]);

  const sampleMap = useMemo(() => {
    const entries = workspaceData?.snapshot?.sampled_files ?? [];
    return entries.reduce<Record<string, string>>((acc, file) => {
      if (file.path && typeof file.content === 'string') {
        acc[file.path] = file.content;
      }
      return acc;
    }, {});
  }, [workspaceData]);

  const uploadMap = useMemo(() => {
    const files = workspaceData?.upload?.files ?? [];
    return files.reduce<Record<string, WorkspaceUploadFile>>((acc, file) => {
      acc[file.path] = file;
      return acc;
    }, {});
  }, [workspaceData]);

  const selectedFileContent = selectedFile ? sampleMap[selectedFile] : undefined;
  const selectedFileUpload = selectedFile ? uploadMap[selectedFile] : undefined;

  const activeStatus = (currentStatus ?? 'idle') as AgentStatusType;
  const hasError = activeStatus === 'error' || !!agentStatus?.error;
  const isProcessing =
    !hasGeneratedCode &&
    !hasError &&
    (activeStatus === 'processing' || activeStatus === 'typing' || activeStatus === 'starting');
  const isWaiting = !isProcessing && !hasGeneratedCode && !hasError;
  const isCompleted = hasGeneratedCode && (currentStatus === 'connected' || currentStatus === 'idle') && !hasError;

  useEffect(() => {
    if (!isProcessing && !isWaiting) {
      setStageIndex(0);
      return;
    }
    const orderedPhaseKeys = PROCESS_PHASES.map(phase => phase.key);
    if (currentPhase && orderedPhaseKeys.includes(currentPhase as PhaseKey)) {
      const newIndex = orderedPhaseKeys.indexOf(currentPhase as PhaseKey);
      if (newIndex !== stageIndex) {
        setStageIndex(newIndex);
      }
      return;
    }
    // Fallback: rotar automáticamente si no hay información de fase
    const interval = setInterval(
      () => setStageIndex(prev => (prev + 1) % orderedPhaseKeys.length),
      10000
    );
    return () => clearInterval(interval);
  }, [isProcessing, isWaiting, currentPhase, stageIndex]);

  const orderedPhaseKeys = useMemo(() => PROCESS_PHASES.map(phase => phase.key), []);
  const stage = PROCESS_PHASES.find(phase => phase.key === orderedPhaseKeys[stageIndex]) ?? PROCESS_PHASES[0];
  const currentPhaseKey = (currentPhase ?? orderedPhaseKeys[stageIndex]) as PhaseKey;
  const nextPhaseKey = currentPhaseKey
    ? orderedPhaseKeys[orderedPhaseKeys.indexOf(currentPhaseKey as PhaseKey) + 1]
    : undefined;

  // Calcular progreso basado en el agentStatus (viene del SSE)
  const progress = useMemo(() => {
    const fallback = Math.round(((stageIndex + 1) / orderedPhaseKeys.length) * 100);
    return agentStatus?.progress ?? fallback;
  }, [agentStatus?.progress, stageIndex, orderedPhaseKeys.length]);

  // Mostrar error si existe
  if (hasError) {
    return (
      <div className="h-full w-full flex items-center justify-center bg-background">
        <div className="flex flex-col items-center justify-center space-y-6 p-8 max-w-xl text-center">
          {/* Avatar de progreso (mostrar incluso con error para ver en qué etapa falló) */}
          <DeveloperProgressAvatar 
            agentStatus={agentStatus} 
            progress={agentStatus?.progress ?? progress} 
          />
          
          <div className="space-y-4">
            <div className="flex justify-center">
              <div className="h-16 w-16 rounded-full bg-destructive/10 flex items-center justify-center">
                <AlertCircle className="h-8 w-8 text-destructive" />
              </div>
            </div>
            
            <div className="space-y-2">
              <h3 className="text-2xl font-bold text-destructive">Error en la generación</h3>
              <p className="text-base text-muted-foreground leading-relaxed">
                {agentStatus?.error || 'Ocurrió un error durante la generación de código'}
              </p>
              {agentStatus?.currentEvent && (
                <p className="text-sm text-muted-foreground">
                  Etapa: {agentStatus.currentEvent.replace('developer.', '')}
                </p>
              )}
              {agentStatus?.progress !== undefined && (
                <p className="text-sm text-muted-foreground">
                  Progreso alcanzado: {agentStatus.progress}%
                </p>
              )}
            </div>
            
            <div className="flex gap-3 justify-center">
              <Button
                variant="outline"
                onClick={() => window.location.reload()}
                className="gap-2"
              >
                <RefreshCw className="w-4 h-4" />
                Reintentar
              </Button>
            </div>
          </div>
        </div>
      </div>
    );
  }

  if (isProcessing || isWaiting) {
    // Debug: Log para verificar datos
    console.log('[DeveloperWorkspace] Rendering progress:', {
      currentPhase,
      currentItem,
      totalItems,
      currentItemTitle,
      phasesSeen,
      phasesCompleted,
      progress: agentStatus?.progress,
      stageIndex,
      currentEvent: agentStatus?.currentEvent,
    });

    const displayTitle = stage.title;
    const phaseSpanMatch = currentItemTitle?.match(/(?:Items|Item)\s+(\d+(?:\s*-\s*\d+)?)/i);
    const phaseSpan = phaseSpanMatch?.[1]?.replace(/\s+/g, '');
    const displayItemLabel = currentItem
      ? `Fase ${currentItem} de ${totalItems ?? '?'}`
      : phaseSpan
        ? `Fase ${phaseSpan} de ${totalItems ?? '?'}`
        : totalItems
          ? `Fase en progreso de ${totalItems}`
          : null;
    const displayDescription = currentItemTitle
      ? `${displayItemLabel ? `${displayItemLabel}: ` : ''}${currentItemTitle}`
      : stage.description;

    return (
      <div className="h-full w-full flex items-center justify-center bg-background">
        <div className="flex flex-col items-center justify-center space-y-6 p-8 max-w-xl text-center">
          {/* Avatar de progreso */}
          <DeveloperProgressAvatar
            agentStatus={agentStatus}
            progress={agentStatus?.progress ?? progress}
          />

          <div className="space-y-3">
            <div className="flex flex-col items-center gap-2">
              <span
                className={`inline-flex items-center px-3 py-1 text-xs font-semibold rounded-full ${stage.pillClass}`}
              >
                {isProcessing ? 'Generando entregables' : 'Preparando ejecución'}
              </span>
            </div>
            <h3 className="text-2xl font-bold text-foreground">{displayTitle}</h3>
            <p className="text-base text-muted-foreground leading-relaxed">{displayDescription}</p>

            {/* Mostrar progreso de items si está disponible */}
            {displayItemLabel && totalItems && (
              <div className="mt-4 space-y-2">
                <div className="flex items-center justify-center gap-2 text-sm text-muted-foreground">
                  <span className="font-medium text-foreground">
                    {displayItemLabel}
                  </span>
                  <span className="text-xs">
                    ({Math.round(((currentItem ?? 1) / totalItems) * 100)}% completado)
                  </span>
                </div>
                <div className="w-full bg-muted rounded-full h-2 overflow-hidden">
                  <div
                    className="h-full bg-gradient-to-r from-blue-500 via-purple-500 to-emerald-500 transition-all duration-500 ease-out"
                    style={{ width: `${((currentItem ?? 1) / totalItems) * 100}%` }}
                  />
                </div>
              </div>
            )}
          </div>
          <StageTimeline activeIndex={stageIndex} phaseKeys={orderedPhaseKeys} phasesCompleted={phasesCompleted} />
          <div className="text-xs text-muted-foreground">
            Próxima etapa:{' '}
            <span className="font-medium text-foreground">
              {PROCESS_PHASES.find(phase => phase.key === nextPhaseKey)?.title ?? 'Cierre de entrega'}
            </span>
          </div>
        </div>
      </div>
    );
  }

  if (isCompleted) {
    const githubInfo = workspaceData?.github;
    const githubRepo = githubInfo?.repository;
    const githubBranch = githubInfo?.branch;
    const githubBranchUrl =
      githubInfo?.branch_url ||
      (githubRepo
        ? `https://github.com/${githubRepo}${githubBranch ? `/tree/${githubBranch}` : ''}`
        : undefined);

    return (
      <div className="flex flex-col h-full border border-border rounded-lg overflow-hidden">
        {/* Banner de GitHub mejorado - Destacado y con mejor diseño */}
        {githubInfo && (
          <div className="relative overflow-hidden border-b border-emerald-500/20 bg-gradient-to-r from-emerald-500/10 via-emerald-500/5 to-transparent px-6 py-4 animate-in slide-in-from-top duration-500">
            {/* Efecto de brillo sutil */}
            <div className="absolute inset-0 bg-gradient-to-r from-transparent via-white/5 to-transparent -translate-x-full animate-shimmer" />
            
            <div className="flex items-center justify-between relative z-10">
              <div className="flex items-center gap-4 flex-1">
                {/* Icono de GitHub con badge de éxito */}
                <div className="relative">
                  <div className="absolute -top-1 -right-1 w-3 h-3 bg-emerald-500 rounded-full border-2 border-background animate-pulse" />
                  <Github className="w-6 h-6 text-emerald-500" />
                </div>
                
                <div className="flex flex-col gap-2 flex-1">
                  {/* Título principal */}
                  <div className="flex items-center gap-3">
                    <span className="text-base font-semibold text-foreground">
                      ✅ Código subido exitosamente a GitHub
                    </span>
                    {githubInfo.files_count && (
                      <span className="px-2 py-0.5 text-xs font-medium bg-emerald-500/20 text-emerald-600 dark:text-emerald-400 rounded-full">
                        {githubInfo.files_count} archivo{githubInfo.files_count > 1 ? 's' : ''}
                      </span>
                    )}
                  </div>
                  
                  {/* Información del repositorio y rama */}
                  <div className="flex items-center gap-4 flex-wrap">
                    {githubRepo && (
                      <a
                        href={`https://github.com/${githubRepo}`}
                        target="_blank"
                        rel="noopener noreferrer"
                        className="text-sm font-medium text-primary hover:text-primary/80 hover:underline flex items-center gap-1.5 transition-colors"
                      >
                        <Github className="w-4 h-4" />
                        <span className="font-mono">{githubRepo}</span>
                        <ExternalLink className="w-3 h-3 opacity-60" />
                      </a>
                    )}
                    
                    {githubInfo.branch && (
                      <a
                        href={githubBranchUrl}
                        target="_blank"
                        rel="noopener noreferrer"
                        className="text-sm text-muted-foreground hover:text-foreground flex items-center gap-1.5 transition-colors group"
                      >
                        <GitBranch className="w-3.5 h-3.5 group-hover:text-emerald-500 transition-colors" />
                        <span className="font-mono">{githubInfo.branch}</span>
                        <ExternalLink className="w-3 h-3 opacity-60" />
                      </a>
                    )}
                    
                    {githubInfo.commit_sha && (
                      <span className="text-xs text-muted-foreground font-mono">
                        {githubInfo.commit_sha.substring(0, 7)}
                      </span>
                    )}
                    
                    {githubInfo.pr_url && (
                      <a
                        href={githubInfo.pr_url}
                        target="_blank"
                        rel="noopener noreferrer"
                        className="text-sm text-muted-foreground hover:text-foreground flex items-center gap-1.5 transition-colors group"
                      >
                        <GitPullRequest className="w-3.5 h-3.5 group-hover:text-blue-500 transition-colors" />
                        <span>PR #{githubInfo.pr_number}</span>
                        <ExternalLink className="w-3 h-3 opacity-60" />
                      </a>
                    )}
                  </div>
                </div>
              </div>
              
              {/* Botones de acción */}
              {githubBranchUrl && (
                <div className="flex items-center gap-2">
                  <Button
                    variant="default"
                    size="sm"
                    asChild
                    className="bg-emerald-600 hover:bg-emerald-700 text-white shadow-lg shadow-emerald-500/20 hover:shadow-emerald-500/30 transition-all"
                  >
                    <a
                      href={githubBranchUrl}
                      target="_blank"
                      rel="noopener noreferrer"
                      className="flex items-center gap-2"
                    >
                      <Github className="w-4 h-4" />
                      Ver en GitHub
                      <ExternalLink className="w-3.5 h-3.5" />
                    </a>
                  </Button>
                  
                  <Button
                    variant="outline"
                    size="sm"
                    asChild
                    className="border-blue-500/50 text-blue-600 hover:bg-blue-50 hover:border-blue-500 dark:text-blue-400 dark:hover:bg-blue-950/30 shadow-sm hover:shadow-md transition-all"
                  >
                    <a
                      href={githubBranchUrl.replace('github.com', 'github.dev')}
                      target="_blank"
                      rel="noopener noreferrer"
                      className="flex items-center gap-2"
                      title="Abrir en VS Code Web (github.dev)"
                    >
                      <svg className="w-4 h-4" viewBox="0 0 24 24" fill="currentColor">
                        <path d="M17.5 0h-9L0 4.5v15L8.5 24h9l8.5-4.5v-15L17.5 0zm0 1.5l7 3.75v13.5l-7 3.75h-9l-7-3.75V5.25l7-3.75h9zM10 7v10l8-5-8-5z"/>
                      </svg>
                      Abrir en VS Code
                      <ExternalLink className="w-3.5 h-3.5" />
                    </a>
                  </Button>
                </div>
              )}
            </div>
          </div>
        )}

        <div className="flex flex-1 overflow-hidden">
          <div className="w-[32%] border-r border-border overflow-auto bg-muted/20">
            <FileExplorer
              tree={workspaceData?.snapshot?.tree ?? null}
              onFileSelect={setSelectedFile}
              selectedFile={selectedFile}
              bucket={workspaceData?.upload?.bucket}
              prefix={workspaceData?.upload?.prefix}
              totalFiles={totalFiles}
            />
          </div>
          <div className="flex-1 overflow-auto bg-background">
            <CodeViewer
              fileName={selectedFile}
              content={selectedFileContent}
              storageInfo={selectedFileUpload}
              bucket={workspaceData?.upload?.bucket}
              projectId={projectId}
              githubRepo={githubRepo}
              githubBranch={githubBranch}
            />
          </div>
        </div>
      </div>
    );
  }

  return (
    <div className="h-full w-full flex items-center justify-center bg-background">
      <div className="flex flex-col items-center justify-center space-y-6 p-8">
        <div className="relative">
          <div className="w-24 h-24 rounded-full bg-blue-500/20 flex items-center justify-center">
            <Code2 className="w-12 h-12 text-blue-500" />
          </div>
        </div>
        <div className="text-center space-y-3 max-w-md">
          <h3 className="text-2xl font-bold text-foreground">Developer - Implementación</h3>
          <p className="text-base text-muted-foreground leading-relaxed">
            El Developer generará el código una vez que el Architect confirme los diagramas.
          </p>
        </div>
      </div>
    </div>
  );
}

function StageTimeline({ activeIndex, phaseKeys, phasesCompleted }: { activeIndex: number; phaseKeys: string[]; phasesCompleted: string[] }) {
  return (
    <div className="w-full">
      <div className="flex items-center gap-2 text-xs text-muted-foreground">
        {phaseKeys.map((key, index) => {
          const stageItem = PROCESS_PHASES.find(phase => phase.key === key) ?? PROCESS_PHASES[0];
          const isActive = index === activeIndex;
          const isCompleted = phasesCompleted.includes(stageItem.key) || index < activeIndex;
          return (
            <div key={stageItem.title} className="flex-1 flex flex-col items-center gap-1">
              <div
                className={`w-full h-1 rounded-full ${
                  isCompleted ? 'bg-primary' : isActive ? 'bg-primary/70 animate-pulse' : 'bg-muted'
                }`}
              />
              <span className={isActive ? 'text-foreground font-medium' : ''}>
                {stageItem.timelineLabel}
              </span>
            </div>
          );
        })}
      </div>
    </div>
  );
}
