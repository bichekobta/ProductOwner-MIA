'use client'

import { createContext, useContext, useEffect, ReactNode } from 'react'
import { useThemeStore } from '@/store/theme-store'

const ThemeProviderContext = createContext<{
  theme: string
  setTheme: (theme: 'light' | 'dark' | 'system') => void
  toggleTheme: () => void
} | null>(null)

export function ThemeProvider({ children }: { children: ReactNode }) {
  const { theme, resolvedTheme, setTheme, toggleTheme } = useThemeStore()

  useEffect(() => {
    // Initialize theme on mount - Forzar tema oscuro por defecto
    if (typeof window !== 'undefined') {
      // Siempre establecer tema oscuro (botón de tema comentado)
      setTheme('dark')
      
      // Listen for system theme changes (deshabilitado - siempre oscuro)
      // const mediaQuery = window.matchMedia('(prefers-color-scheme: dark)')
      // const handleChange = () => {
      //   if (theme === 'system') {
      //     setTheme('system')
      //   }
      // }
      // mediaQuery.addEventListener('change', handleChange)
      // return () => mediaQuery.removeEventListener('change', handleChange)
    }
  }, [setTheme])

  return (
    <ThemeProviderContext.Provider
      value={{
        theme: resolvedTheme,
        setTheme,
        toggleTheme,
      }}
    >
      {children}
    </ThemeProviderContext.Provider>
  )
}

export const useTheme = () => {
  const context = useContext(ThemeProviderContext)
  if (!context) {
    throw new Error('useTheme must be used within a ThemeProvider')
  }
  return context
}