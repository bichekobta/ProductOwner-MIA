"use client";

import { AgentType, AgentStatusType } from '@/types/agent-types';
import { cn } from '@/lib/utils';

interface AgentStatusIndicatorProps {
  agent: AgentType;
  status: AgentStatusType;
  className?: string;
  showLabel?: boolean;
  size?: 'sm' | 'md' | 'lg';
}

const statusConfig: Record<
  AgentStatusType,
  { color: string; label: string; pulse: boolean }
> = {
  idle: {
    color: 'bg-gray-400',
    label: 'Inactivo',
    pulse: false,
  },
  connecting: {
    color: 'bg-yellow-400',
    label: 'Conectando',
    pulse: true,
  },
  connected: {
    color: 'bg-green-400',
    label: 'Conectado',
    pulse: false,
  },
  processing: {
    color: 'bg-blue-400',
    label: 'Procesando',
    pulse: true,
  },
  typing: {
    color: 'bg-purple-400',
    label: 'Escribiendo',
    pulse: true,
  },
  error: {
    color: 'bg-red-400',
    label: 'Error',
    pulse: false,
  },
  disconnected: {
    color: 'bg-gray-300',
    label: 'Desconectado',
    pulse: false,
  },
  starting: {
    color: 'bg-blue-300',
    label: 'Iniciando',
    pulse: true,
  },
};

const sizeConfig = {
  sm: 'w-2 h-2',
  md: 'w-3 h-3',
  lg: 'w-4 h-4',
};

export function AgentStatusIndicator({
  agent,
  status,
  className,
  showLabel = false,
  size = 'md',
}: AgentStatusIndicatorProps) {
  const config = statusConfig[status] ?? statusConfig.connected;
  const sizeClass = sizeConfig[size] ?? sizeConfig.md;

  return (
    <div className={cn('flex items-center gap-2', className)}>
      <div className="relative">
        <div
          className={cn(
            'rounded-full',
            sizeClass,
            config.color,
            config.pulse && 'animate-pulse'
          )}
        />
        {status === 'typing' && (
          <div className={cn(
            'absolute inset-0 rounded-full animate-ping',
            config.color,
            'opacity-75'
          )} />
        )}
      </div>
      {showLabel && (
        <span className="text-xs text-muted-foreground">
          {config.label}
        </span>
      )}
    </div>
  );
}
