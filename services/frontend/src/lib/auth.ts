/**
 * Authentication utilities
 */

export interface User {
  id: string;
  name: string;
  email: string;
}

export interface LoginResponse {
  access_token: string;
  refresh_token: string;
  token_type: string;
  expires_in: number; // seconds
  user: User;
}

export function getCurrentUser(): User | null {
  if (typeof window === 'undefined') return null;
  
  const userStr = localStorage.getItem('auth_user');
  if (!userStr) return null;
  
  try {
    return JSON.parse(userStr);
  } catch {
    return null;
  }
}

export function isAuthenticated(): boolean {
  if (typeof window === 'undefined') return false;
  
  const token = getToken();
  const user = getCurrentUser();
  
  // Validar que exista token y usuario
  return !!(token && user);
}

export async function login(email: string, password: string): Promise<LoginResponse> {
  // 🔒 AUTENTICACIÓN REAL contra REST API - JSON Format
  // En producción, usar el mismo dominio del frontend
  // En desarrollo, usar variable de entorno o localhost
  // Automáticamente usa HTTPS si la página es HTTPS (previene Mixed Content)
  let REST_API_URL: string;
  if (typeof window !== 'undefined') {
    const envUrl = process.env.NEXT_PUBLIC_REST_API_URL;
    if (envUrl) {
      try {
        const url = new URL(envUrl);
        // Si página es HTTPS, forzar API a HTTPS
        if (window.location.protocol === 'https:' && url.protocol === 'http:') {
          url.protocol = 'https:';
          REST_API_URL = url.toString().replace(/\/$/, '');
        } else {
          REST_API_URL = envUrl.replace(/\/$/, '');
        }
      } catch {
        REST_API_URL = window.location.origin;
      }
    } else {
      REST_API_URL = window.location.origin;
    }
  } else {
    REST_API_URL = process.env.NEXT_PUBLIC_REST_API_URL || 'http://localhost:8000';
  }
  
  // Validación frontend
  if (!email || !email.includes('@')) {
    throw new Error('❌ Email inválido. Verifica el formato.');
  }
  
  if (!password || password.length < 3) {
    throw new Error('❌ La contraseña debe tener al menos 3 caracteres.');
  }
  
  try {
    const response = await fetch(`${REST_API_URL}/v1/auth/login`, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
      },
      body: JSON.stringify({ 
        user: email,      // Backend acepta 'user' o 'email'
        password: password 
      }),
    });

    if (!response.ok) {
      // Credenciales inválidas
      if (response.status === 401 || response.status === 400) {
        throw new Error('❌ Credenciales inválidas. Verifica tu email y contraseña.');
      }
      throw new Error('Error al conectar con el servidor. Intenta nuevamente.');
    }

    const data = await response.json();
    
    // Validar respuesta (el backend solo devuelve access_token, token_type, expires_in)
    if (!data.access_token) {
      throw new Error('Respuesta inválida del servidor.');
    }

    // Guardar tokens y usuario
    if (typeof window !== 'undefined') {
      // Guardar access token
      saveToken(data.access_token);
      
      // El backend no devuelve refresh_token, solo access_token
      // Si hay refresh_token en la respuesta, guardarlo; si no, dejarlo vacío
      if (data.refresh_token) {
        localStorage.setItem('refresh_token', data.refresh_token);
      }
      
      // Calcular y guardar hora de expiración del access token
      const expiresAt = Date.now() + ((data.expires_in || 86400) * 1000);
      localStorage.setItem('token_expires_at', expiresAt.toString());
      
      // Obtener información del usuario desde /me
      try {
        const meResponse = await fetch(`${REST_API_URL}/v1/auth/me`, {
          headers: {
            'Authorization': `Bearer ${data.access_token}`,
          },
        });
        
        if (meResponse.ok) {
          const userData = await meResponse.json();
          localStorage.setItem('auth_user', JSON.stringify({
            id: userData.user_id || userData.id || '1',
            name: userData.email?.split('@')[0] || 'Usuario',
            email: userData.email || email,
          }));
        } else {
          // Si falla /me, usar datos básicos del email
          localStorage.setItem('auth_user', JSON.stringify({
            id: '1',
            name: email.split('@')[0],
            email: email,
          }));
        }
      } catch (error) {
        // Si falla /me, usar datos básicos del email
        localStorage.setItem('auth_user', JSON.stringify({
          id: '1',
          name: email.split('@')[0],
          email: email,
        }));
      }
    }

    // Iniciar auto-refresh timer
    startTokenRefreshTimer();

    // Retornar respuesta compatible con LoginResponse
    const user = getCurrentUser();
    return {
      access_token: data.access_token,
      refresh_token: data.refresh_token || '', // El backend no lo devuelve, pero mantenemos compatibilidad
      token_type: data.token_type || 'bearer',
      expires_in: data.expires_in || 86400,
      user: user || {
        id: '1',
        name: email.split('@')[0],
        email: email,
      },
    };
  } catch (error) {
    // Re-lanzar error para que el componente de login lo capture
    if (error instanceof Error) {
      throw error;
    }
    throw new Error('Error de conexión. Verifica tu red.');
  }
}

export async function logout(): Promise<void> {
  // Detener el timer de auto-refresh
  stopTokenRefreshTimer();
  
  // Clear authentication tokens
  clearToken();
  
  // 🔥 CRÍTICO: Limpiar store persistido para evitar fugas de información
  if (typeof window !== 'undefined') {
    localStorage.removeItem('auth_user');  // 🔒 Limpiar usuario
    localStorage.removeItem('refresh_token');  // 🔒 Limpiar refresh token
    localStorage.removeItem('token_expires_at');  // 🔒 Limpiar expiración
    localStorage.removeItem('project-store');
    // También limpiar cualquier sessionId almacenado
    Object.keys(localStorage).forEach(key => {
      if (key.startsWith('session_id')) {
        localStorage.removeItem(key);
      }
    });
  }
  
  // TODO: Llamar a API de logout si existe
  // const REST_API_URL = process.env.NEXT_PUBLIC_REST_API_URL || 'http://localhost:8000';
  // await fetch(`${REST_API_URL}/api/v1/auth/logout`, { method: 'POST' });
  
  // Redirigir a login
  if (typeof window !== 'undefined') {
    window.location.href = '/login';
  }
}

export function saveToken(token: string): void {
  // TODO: Implement actual token storage (localStorage, cookies, etc.)
  if (typeof window !== 'undefined') {
    localStorage.setItem('auth_token', token);
  }
}

export function getToken(): string | null {
  // TODO: Implement actual token retrieval
  if (typeof window !== 'undefined') {
    return localStorage.getItem('auth_token');
  }
  return null;
}

export function clearToken(): void {
  // TODO: Implement actual token clearing
  if (typeof window !== 'undefined') {
    localStorage.removeItem('auth_token');
  }
}

// ============================================
// AUTO-REFRESH TOKEN SYSTEM
// ============================================

let refreshTimerId: NodeJS.Timeout | null = null;

/**
 * Verifica si el token está próximo a expirar (menos de 5 minutos).
 */
export function isTokenExpiringSoon(): boolean {
  if (typeof window === 'undefined') return false;
  
  const expiresAtStr = localStorage.getItem('token_expires_at');
  if (!expiresAtStr) return true; // Si no hay expiración guardada, asumir que expiró
  
  const expiresAt = parseInt(expiresAtStr, 10);
  const now = Date.now();
  const fiveMinutes = 5 * 60 * 1000; // 5 minutos en milisegundos
  
  return (expiresAt - now) < fiveMinutes;
}

/**
 * Refresca el access token usando el refresh token.
 */
export async function refreshAccessToken(): Promise<boolean> {
  if (typeof window === 'undefined') return false;
  
  const refreshToken = localStorage.getItem('refresh_token');
  if (!refreshToken) {
    console.warn('⚠️ No refresh token found, redirecting to login');
    await logout();
    return false;
  }
  
  // Asegurar HTTPS si la página es HTTPS (previene Mixed Content)
  let REST_API_URL: string;
  const envUrl = process.env.NEXT_PUBLIC_REST_API_URL;
  if (envUrl) {
    try {
      const url = new URL(envUrl);
      if (window.location.protocol === 'https:' && url.protocol === 'http:') {
        url.protocol = 'https:';
        REST_API_URL = url.toString().replace(/\/$/, '');
      } else {
        REST_API_URL = envUrl.replace(/\/$/, '');
      }
    } catch {
      REST_API_URL = window.location.origin;
    }
  } else {
    REST_API_URL = window.location.origin;
  }
  
  try {
    const response = await fetch(`${REST_API_URL}/v1/auth/refresh`, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
      },
      body: JSON.stringify({ refresh_token: refreshToken }),
    });
    
    if (!response.ok) {
      // Si el refresh token expiró o es inválido, hacer logout
      console.error('❌ Failed to refresh token, logging out');
      await logout();
      return false;
    }
    
    const data = await response.json();
    
    // Guardar nuevo access token
    saveToken(data.access_token);
    
    // Actualizar tiempo de expiración
    const expiresAt = Date.now() + (data.expires_in * 1000);
    localStorage.setItem('token_expires_at', expiresAt.toString());
    
    console.log('✅ Token refreshed successfully');
    return true;
  } catch (error) {
    console.error('❌ Error refreshing token:', error);
    await logout();
    return false;
  }
}

/**
 * Inicia el timer de auto-refresh.
 * Verifica cada minuto si el token está próximo a expirar.
 */
export function startTokenRefreshTimer(): void {
  if (typeof window === 'undefined') return;
  
  // Detener timer anterior si existe
  stopTokenRefreshTimer();
  
  // Verificar cada 60 segundos
  refreshTimerId = setInterval(async () => {
    if (isTokenExpiringSoon()) {
      console.log('🔄 Token expiring soon, refreshing...');
      await refreshAccessToken();
    }
  }, 60 * 1000); // 60 segundos
  
  console.log('✅ Token refresh timer started');
}

/**
 * Detiene el timer de auto-refresh.
 */
export function stopTokenRefreshTimer(): void {
  if (refreshTimerId) {
    clearInterval(refreshTimerId);
    refreshTimerId = null;
    console.log('🛑 Token refresh timer stopped');
  }
}

/**
 * Maneja errores 401 redirigiendo a /login.
 * Usar en interceptores de fetch/axios.
 */
export function handleUnauthorized(): void {
  if (typeof window !== 'undefined') {
    console.warn('⚠️ 401 Unauthorized detected, redirecting to login');
    logout();
  }
}

