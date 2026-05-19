'use client'

import { MessageSquare, Trash2 } from 'lucide-react'
import { Button } from '@/components/ui/button'
import { ScrollArea } from '@/components/ui/scroll-area'
import { useChat } from '@/hooks/use-chat'
import { cn } from '@/lib/utils'

interface SidebarContentProps {
  isCollapsed: boolean
}

export function SidebarContent({ isCollapsed }: SidebarContentProps) {
  const {
    conversations,
    activeConversationId,
    setActiveConversation,
    deleteConversation,
  } = useChat()

  if (isCollapsed) {
    return (
      <div className="flex flex-col gap-2 p-2">
        {conversations.slice(0, 5).map((conversation) => (
          <Button
            key={conversation.id}
            variant={activeConversationId === conversation.id ? 'secondary' : 'ghost'}
            size="icon"
            onClick={() => setActiveConversation(conversation.id)}
            className="h-10 w-10"
          >
            <MessageSquare className="h-4 w-4" />
            <span className="sr-only">{conversation.title}</span>
          </Button>
        ))}
      </div>
    )
  }

  return (
    <ScrollArea className="flex-1 px-2">
      <div className="space-y-1 py-2">
        {conversations.length === 0 ? (
          <div className="px-3 py-4 text-sm text-muted-foreground text-center">
            No conversations yet
          </div>
        ) : (
          conversations.map((conversation) => (
            <div
              key={conversation.id}
              className={cn(
                "group flex items-center gap-2 rounded-lg px-3 py-2 text-sm transition-colors hover:bg-accent",
                activeConversationId === conversation.id && "bg-accent"
              )}
            >
              <MessageSquare className="h-4 w-4 shrink-0" />
              <button
                onClick={() => setActiveConversation(conversation.id)}
                className="flex-1 truncate text-left"
              >
                {conversation.title}
              </button>
              <Button
                variant="ghost"
                size="icon"
                onClick={(e) => {
                  e.stopPropagation()
                  deleteConversation(conversation.id)
                }}
                className="h-6 w-6 opacity-0 group-hover:opacity-100 transition-opacity"
              >
                <Trash2 className="h-3 w-3" />
                <span className="sr-only">Delete conversation</span>
              </Button>
            </div>
          ))
        )}
      </div>
    </ScrollArea>
  )
}