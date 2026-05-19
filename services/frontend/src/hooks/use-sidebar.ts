'use client'

import { useEffect } from 'react'
import { useSidebarStore } from '@/store/sidebar-store'

export function useSidebar() {
  const {
    isCollapsed,
    isMobileOpen,
    toggleSidebar,
    setSidebarCollapsed,
    setMobileOpen,
    closeMobile,
  } = useSidebarStore()

  // Auto-collapse on mobile
  useEffect(() => {
    const handleResize = () => {
      if (window.innerWidth < 768) {
        setSidebarCollapsed(false)
        setMobileOpen(false)
      }
    }

    handleResize()
    window.addEventListener('resize', handleResize)
    return () => window.removeEventListener('resize', handleResize)
  }, [setSidebarCollapsed, setMobileOpen])

  return {
    isCollapsed,
    isMobileOpen,
    toggleSidebar,
    setSidebarCollapsed,
    setMobileOpen,
    closeMobile,
  }
}