"use client";

import { useEffect } from 'react';
import { isAuthenticated, startTokenRefreshTimer, stopTokenRefreshTimer } from '@/lib/auth';

/**
 * AuthProvider
 * 
 * Provider que maneja:
 * - Auto-refresh de tokens cuando el usuario está autenticado
 * - Limpieza de timers cuando se desmonta
 */
export function AuthProvider({ children }: { children: React.ReactNode }) {
  useEffect(() => {
    // Solo iniciar el timer si el usuario está autenticado
    if (isAuthenticated()) {
      console.log('✅ User authenticated, starting token refresh timer');
      startTokenRefreshTimer();
    }

    // Cleanup: detener el timer cuando el componente se desmonta
    return () => {
      stopTokenRefreshTimer();
    };
  }, []);

  return <>{children}</>;
}

