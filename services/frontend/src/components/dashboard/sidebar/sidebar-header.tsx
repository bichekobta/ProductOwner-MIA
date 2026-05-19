'use client'

import { PanelLeftClose, PanelLeftOpen, Plus } from 'lucide-react'
import { Button } from '@/components/ui/button'
import { useSidebar } from '@/hooks/use-sidebar'
import { useChat } from '@/hooks/use-chat'

interface SidebarHeaderProps {
  isCollapsed: boolean
}

export function SidebarHeader({ isCollapsed }: SidebarHeaderProps) {
  const { toggleSidebar } = useSidebar()
  const { createNewConversation } = useChat()

  return (
    <div className="flex items-center justify-between p-4 border-b">
      {!isCollapsed && (
        <div className="flex items-center gap-2">
          <h1 className="text-lg font-semibold">ReqAgent</h1>
        </div>
      )}

      <div className="flex items-center gap-1">
        {!isCollapsed && (
          <Button
            variant="ghost"
            size="icon"
            onClick={createNewConversation}
            className="h-8 w-8"
          >
            <Plus className="h-4 w-4" />
            <span className="sr-only">New chat</span>
          </Button>
        )}

        <Button
          variant="ghost"
          size="icon"
          onClick={toggleSidebar}
          className="h-8 w-8"
        >
          {isCollapsed ? (
            <PanelLeftOpen className="h-4 w-4" />
          ) : (
            <PanelLeftClose className="h-4 w-4" />
          )}
          <span className="sr-only">Toggle sidebar</span>
        </Button>
      </div>
    </div>
  )
}