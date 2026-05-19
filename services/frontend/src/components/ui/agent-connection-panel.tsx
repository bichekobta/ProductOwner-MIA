"use client";

import { AgentType, AgentStatus } from '@/types/agent-types';
import { AgentStatusIndicator } from './agent-status-indicator';
import { Button } from './button';
import { cn } from '@/lib/utils';
import { RefreshCw, Wifi, WifiOff } from 'lucide-react';

interface AgentConnectionPanelProps {
  agentStatus: Record<AgentType, AgentStatus>;
  isConnected: Record<AgentType, boolean>;
  onConnect: (agent: AgentType) => void;
  onDisconnect: (agent: AgentType) => void;
  onReconnectAll: () => void;
  className?: string;
}

const agentNames = {
  pm: 'PMO',
  architect: 'Architect',
  developer: 'Developer',
};

const agentColors = {
  pm: 'border-emerald-200 bg-emerald-50/50',
  architect: 'border-blue-200 bg-blue-50/50',
  developer: 'border-purple-200 bg-purple-50/50',
};

export function AgentConnectionPanel({
  agentStatus,
  isConnected,
  onConnect,
  onDisconnect,
  onReconnectAll,
  className,
}: AgentConnectionPanelProps) {
  const agents: AgentType[] = ['pm', 'architect', 'developer'];
  const connectedCount = Object.values(isConnected).filter(Boolean).length;

  return (
    <div className={cn('space-y-3', className)}>
      <div className="flex items-center justify-between">
        <h3 className="text-sm font-medium text-foreground">
          Estado de Agentes ({connectedCount}/3)
        </h3>
        <Button
          variant="outline"
          size="sm"
          onClick={onReconnectAll}
          className="h-7 px-2 text-xs"
        >
          <RefreshCw className="h-3 w-3 mr-1" />
          Reconectar
        </Button>
      </div>

      <div className="space-y-2">
        {agents.map((agent) => (
          <div
            key={agent}
            className={cn(
              'flex items-center justify-between p-2 rounded-lg border',
              agentColors[agent]
            )}
          >
            <div className="flex items-center gap-2">
              <AgentStatusIndicator
                agent={agent}
                status={agentStatus[agent].status}
                size="sm"
              />
              <span className="text-sm font-medium">
                {agentNames[agent]}
              </span>
            </div>

            <div className="flex items-center gap-2">
              {agentStatus[agent].error && (
                <span className="text-xs text-red-500 max-w-20 truncate" title={agentStatus[agent].error}>
                  {agentStatus[agent].error}
                </span>
              )}

              <Button
                variant="ghost"
                size="sm"
                onClick={() => isConnected[agent] ? onDisconnect(agent) : onConnect(agent)}
                className="h-6 w-6 p-0"
                title={isConnected[agent] ? 'Desconectar' : 'Conectar'}
              >
                {isConnected[agent] ? (
                  <WifiOff className="h-3 w-3" />
                ) : (
                  <Wifi className="h-3 w-3" />
                )}
              </Button>
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}