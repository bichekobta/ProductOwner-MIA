'use client'

import { useChatStore } from '@/store/chat-store'

export function useChat() {
  const {
    conversations,
    activeConversationId,
    isLoading,
    error,
    sendMessage,
    createNewConversation,
    setActiveConversation,
    deleteConversation,
    updateConversationTitle,
  } = useChatStore()

  const activeConversation = conversations.find(
    conv => conv.id === activeConversationId
  )

  const messages = activeConversation?.messages || []

  return {
    conversations,
    activeConversation,
    activeConversationId,
    messages,
    isLoading,
    error,
    sendMessage,
    createNewConversation,
    setActiveConversation,
    deleteConversation,
    updateConversationTitle,
  }
}