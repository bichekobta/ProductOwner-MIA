'use client'

import { create } from 'zustand'
import { persist } from 'zustand/middleware'
import type { SidebarState } from '@/types/dashboard'

interface SidebarStore extends SidebarState {
  toggleSidebar: () => void
  setSidebarCollapsed: (collapsed: boolean) => void
  setMobileOpen: (open: boolean) => void
  closeMobile: () => void
}

export const useSidebarStore = create<SidebarStore>()(
  persist(
    (set) => ({
      isCollapsed: false,
      isMobileOpen: false,
      toggleSidebar: () =>
        set((state) => ({ isCollapsed: !state.isCollapsed })),
      setSidebarCollapsed: (collapsed: boolean) =>
        set({ isCollapsed: collapsed }),
      setMobileOpen: (open: boolean) =>
        set({ isMobileOpen: open }),
      closeMobile: () =>
        set({ isMobileOpen: false }),
    }),
    {
      name: 'sidebar-storage',
      partialize: (state) => ({ isCollapsed: state.isCollapsed }),
    }
  )
)