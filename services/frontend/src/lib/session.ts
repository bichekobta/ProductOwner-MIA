/**
 * Session management utilities
 */

export interface Session {
  id: string;
  userId: string;
  createdAt: Date;
  expiresAt: Date;
}

export function getSession(): Session | null {
  // TODO: Implement actual session retrieval
  return null;
}

export function setSession(session: Session): void {
  // TODO: Implement actual session storage
}

export function clearSession(): void {
  // TODO: Implement actual session clearing
}

export function isSessionValid(session: Session | null): boolean {
  if (!session) return false;
  return session.expiresAt > new Date();
}

export function getOrCreateSessionId(projectId?: string): string {
  // Get or create a session ID, optionally scoped to a project
  if (typeof window !== 'undefined') {
    const key = projectId ? `session_id_${projectId}` : 'session_id';
    let sessionId = localStorage.getItem(key);
    if (!sessionId) {
      sessionId = crypto.randomUUID();
      localStorage.setItem(key, sessionId);
    }
    return sessionId;
  }
  // Fallback for server-side
  return crypto.randomUUID();
}

