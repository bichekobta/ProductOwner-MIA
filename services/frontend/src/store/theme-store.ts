'use client'

import { create } from 'zustand'
import { persist } from 'zustand/middleware'
import type { Theme, ThemeState } from '@/types/theme'

interface ThemeStore extends ThemeState {
  setTheme: (theme: Theme) => void
  toggleTheme: () => void
}

export const useThemeStore = create<ThemeStore>()(
  persist(
    (set, get) => ({
      theme: 'dark',
      resolvedTheme: 'dark',
      setTheme: (theme: Theme) => {
        const resolvedTheme = theme === 'system'
          ? (window.matchMedia('(prefers-color-scheme: dark)').matches ? 'dark' : 'light')
          : theme

        set({ theme, resolvedTheme })

        // Update document class
        const root = window.document.documentElement
        root.classList.remove('light', 'dark')
        root.classList.add(resolvedTheme)
      },
      toggleTheme: () => {
        const { theme } = get()
        const newTheme = theme === 'dark' ? 'light' : 'dark'
        get().setTheme(newTheme)
      },
    }),
    {
      name: 'theme-storage',
      onRehydrateStorage: () => (state) => {
        if (state) {
          // Re-apply theme on hydration
          const theme = state.theme
          const resolvedTheme = theme === 'system'
            ? (window.matchMedia('(prefers-color-scheme: dark)').matches ? 'dark' : 'light')
            : theme

          state.resolvedTheme = resolvedTheme

          const root = window.document.documentElement
          root.classList.remove('light', 'dark')
          root.classList.add(resolvedTheme)
        }
      },
    }
  )
)