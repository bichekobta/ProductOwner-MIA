'use client';

import { useMemo } from 'react';
import { Code2 } from 'lucide-react';
import type { AgentStatus, AgentStatusType } from '@/types/agent-types';

interface DeveloperProgressAvatarProps {
  agentStatus?: AgentStatus | null;
  progress?: number; // 0-100
}

// Mapeo de eventos a porcentaje de progreso
const EVENT_PROGRESS_MAP: Record<string, number> = {
  'developer.retrieval_started': 10,
  'developer.qdrant_retrieved': 20,
  'developer.jira_retrieved': 25,
  'developer.confluence_retrieved': 30,
  'developer.retrieval_completed': 33,
  'developer.coder_started': 35,
  'developer.coder_command': 50, // Se actualiza dinámicamente
  'developer.coder_completed': 66,
  'developer.finalizer_vcs_skipped': 80,
  'developer.finalizer_completed': 100,
};

export default function DeveloperProgressAvatar({
  agentStatus,
  progress: explicitProgress,
}: DeveloperProgressAvatarProps) {
  const currentStatus = agentStatus?.status;
  const activeStatus = (currentStatus ?? 'idle') as AgentStatusType;

  // Calcular progreso basado en estado y eventos
  const calculatedProgress = useMemo(() => {
    // Si hay progreso explícito, usarlo
    if (explicitProgress !== undefined) {
      return Math.min(100, Math.max(0, explicitProgress));
    }

    // Calcular basado en estado
    if (activeStatus === 'idle' || activeStatus === 'disconnected') {
      return 0;
    }
    if (activeStatus === 'connected') {
      return 100;
    }
    if (activeStatus === 'processing' || activeStatus === 'typing' || activeStatus === 'starting') {
      // Progreso estimado basado en el estado
      // Esto se puede mejorar con eventos específicos
      return 50; // Valor por defecto cuando está procesando
    }
    return 0;
  }, [activeStatus, explicitProgress]);

  const progress = calculatedProgress;
  const circumference = 2 * Math.PI * 45; // radio = 45
  const offset = circumference - (progress / 100) * circumference;

  const getProgressColor = () => {
    if (hasError) return '#ef4444'; // red-500
    if (progress < 33) return '#3b82f6'; // blue-500
    if (progress < 66) return '#a855f7'; // purple-500
    return '#10b981'; // emerald-500
  };

  const getProgressBgColor = () => {
    if (hasError) return '#ef444420'; // red-500/20
    if (progress < 33) return '#3b82f620'; // blue-500/20
    if (progress < 66) return '#a855f720'; // purple-500/20
    return '#10b98120'; // emerald-500/20
  };

  const getTextColor = () => {
    if (hasError) return 'text-red-500';
    if (progress < 33) return 'text-blue-500';
    if (progress < 66) return 'text-purple-500';
    return 'text-emerald-500';
  };

  const isActive = activeStatus === 'processing' || activeStatus === 'typing' || activeStatus === 'starting';
  const hasError = activeStatus === 'error';

  const progressColor = getProgressColor();
  const progressBgColor = getProgressBgColor();
  const textColor = getTextColor();

  return (
    <div className="relative w-24 h-24">
      {/* Círculo de fondo */}
      <svg className="w-24 h-24 transform -rotate-90" viewBox="0 0 100 100">
        {/* Círculo de fondo (gris) */}
        <circle
          cx="50"
          cy="50"
          r="45"
          fill="none"
          stroke={progressBgColor}
          strokeWidth="8"
        />
        {/* Círculo de progreso */}
        <circle
          cx="50"
          cy="50"
          r="45"
          fill="none"
          stroke={progressColor}
          strokeWidth="8"
          strokeLinecap="round"
          strokeDasharray={circumference}
          strokeDashoffset={offset}
          className="transition-all duration-500 ease-out"
        />
      </svg>

      {/* Contenido central */}
      <div className="absolute inset-0 flex flex-col items-center justify-center">
        <Code2
          className={`w-8 h-8 ${textColor} ${isActive ? 'animate-pulse' : ''}`}
        />
        <span className={`text-xs font-bold mt-1 ${textColor}`}>
          {progress}%
        </span>
      </div>

      {/* Indicador de estado activo */}
      {isActive && !hasError && (
        <div className="absolute -top-1 -right-1">
          <div className="w-4 h-4 bg-green-500 rounded-full animate-ping" />
          <div className="absolute inset-0 w-4 h-4 bg-green-500 rounded-full" />
        </div>
      )}
      
      {/* Indicador de error */}
      {hasError && (
        <div className="absolute -top-1 -right-1">
          <div className="w-4 h-4 bg-red-500 rounded-full" />
        </div>
      )}
    </div>
  );
}

