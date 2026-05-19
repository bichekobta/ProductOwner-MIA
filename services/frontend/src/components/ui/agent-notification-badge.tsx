"use client";

import { Badge } from '@/components/ui/badge';
import { AgentType } from '@/types/agent-types';
import { cn } from '@/lib/utils';

interface AgentNotificationBadgeProps {
  agent: AgentType;
  count: number;
  className?: string;
  variant?: 'default' | 'secondary' | 'destructive' | 'outline';
}

const agentColors = {
  pm: 'bg-emerald-500 hover:bg-emerald-600',
  architect: 'bg-blue-500 hover:bg-blue-600',
  developer: 'bg-purple-500 hover:bg-purple-600',
};

export function AgentNotificationBadge({
  agent,
  count,
  className,
  variant = 'default',
}: AgentNotificationBadgeProps) {
  if (count === 0) return null;

  return (
    <Badge
      variant={variant}
      className={cn(
        'min-w-5 h-5 px-1.5 text-xs font-medium rounded-full',
        variant === 'default' && agentColors[agent],
        className
      )}
    >
      {count > 99 ? '99+' : count}
    </Badge>
  );
}