'use client'

import { create } from 'zustand'
import { persist } from 'zustand/middleware'
import type { Conversation, Message, ChatState } from '@/types/chat'
import { generateUUID } from '@/lib/uuid'

interface ChatStore extends ChatState {
  sendMessage: (content: string) => Promise<void>
  createNewConversation: () => void
  setActiveConversation: (id: string) => void
  deleteConversation: (id: string) => void
  updateConversationTitle: (id: string, title: string) => void
}

export const useChatStore = create<ChatStore>()(
  persist(
    (set, get) => ({
      conversations: [],
      activeConversationId: null,
      isLoading: false,
      error: null,

      sendMessage: async (content: string) => {
        const { activeConversationId, conversations } = get()

        if (!activeConversationId) {
          get().createNewConversation()
          return get().sendMessage(content)
        }

        const userMessage: Message = {
          id: generateUUID(),
          content,
          role: 'user',
          timestamp: new Date(),
          conversationId: activeConversationId,
        }

        set({ isLoading: true, error: null })

        // Add user message
        const updatedConversations = conversations.map(conv =>
          conv.id === activeConversationId
            ? {
                ...conv,
                messages: [...conv.messages, userMessage],
                updatedAt: new Date(),
                title: conv.messages.length === 0 ? content.slice(0, 50) + '...' : conv.title
              }
            : conv
        )

        set({ conversations: updatedConversations })

        try {
          // Simulate AI response (replace with actual API call)
          await new Promise(resolve => setTimeout(resolve, 1000))

          const assistantMessage: Message = {
            id: generateUUID(),
            content: `This is a simulated response to: "${content}"`,
            role: 'assistant',
            timestamp: new Date(),
            conversationId: activeConversationId,
          }

          const finalConversations = get().conversations.map(conv =>
            conv.id === activeConversationId
              ? {
                  ...conv,
                  messages: [...conv.messages, assistantMessage],
                  updatedAt: new Date()
                }
              : conv
          )

          set({ conversations: finalConversations, isLoading: false })
        } catch (error) {
          set({
            error: error instanceof Error ? error.message : 'Failed to send message',
            isLoading: false
          })
        }
      },

      createNewConversation: () => {
        const newConversation: Conversation = {
          id: generateUUID(),
          title: 'New Chat',
          messages: [],
          createdAt: new Date(),
          updatedAt: new Date(),
        }

        set((state) => ({
          conversations: [newConversation, ...state.conversations],
          activeConversationId: newConversation.id,
        }))
      },

      setActiveConversation: (id: string) =>
        set({ activeConversationId: id }),

      deleteConversation: (id: string) =>
        set((state) => ({
          conversations: state.conversations.filter(conv => conv.id !== id),
          activeConversationId: state.activeConversationId === id ? null : state.activeConversationId,
        })),

      updateConversationTitle: (id: string, title: string) =>
        set((state) => ({
          conversations: state.conversations.map(conv =>
            conv.id === id ? { ...conv, title } : conv
          ),
        })),
    }),
    {
      name: 'chat-storage',
    }
  )
)