/**
 * Store global NO REACTIVO para manejo de typing y typingLock
 * 
 * Este store es completamente independiente del ciclo de render de React.
 * No usa useState, no causa re-renders, y persiste entre renders.
 * 
 * Diseñado para sobrevivir:
 * - Event handlers
 * - SSE listeners
 * - Backlog updates
 * - Heartbeats
 * - Cualquier actualización de estado global
 */

import { AgentType } from '@/types/agent-types';

type TypingCallback = (value: boolean) => void;
type TypingLockCallback = (value: boolean) => void;

class TypingStore {
  // Estado interno - NO reactivo
  private typingState: Record<AgentType, boolean> = {
    pm: false,
    architect: false,
    developer: false,
  };

  private typingLockState: Record<AgentType, boolean> = {
    pm: false,
    architect: false,
    developer: false,
  };

  // Suscriptores por agente
  private typingSubscribers: Record<AgentType, Set<TypingCallback>> = {
    pm: new Set(),
    architect: new Set(),
    developer: new Set(),
  };

  private typingLockSubscribers: Record<AgentType, Set<TypingLockCallback>> = {
    pm: new Set(),
    architect: new Set(),
    developer: new Set(),
  };

  /**
   * Activa/desactiva typing para un agente
   * NO causa re-renders, solo actualiza el estado interno
   */
  setTyping(agent: AgentType, value: boolean): void {
    const previousValue = this.typingState[agent];
    
    // Solo actualizar si cambió el valor
    if (previousValue !== value) {
      this.typingState[agent] = value;
      
      // Notificar a todos los suscriptores
      this.typingSubscribers[agent].forEach(callback => {
        try {
          callback(value);
        } catch (error) {
          console.error(`Error en callback de typing para ${agent}:`, error);
        }
      });
      
      console.log(`[TypingStore] setTyping(${agent}, ${value})`);
    }
  }

  /**
   * Obtiene el estado actual de typing sin causar re-renders
   */
  getTyping(agent: AgentType): boolean {
    return this.typingState[agent];
  }

  /**
   * Suscribe a cambios de typing para un agente
   * Retorna función de unsubscribe
   */
  subscribeTyping(agent: AgentType, callback: TypingCallback): () => void {
    this.typingSubscribers[agent].add(callback);
    
    // Llamar inmediatamente con el valor actual
    callback(this.typingState[agent]);
    
    // Retornar función de unsubscribe
    return () => {
      this.typingSubscribers[agent].delete(callback);
    };
  }

  /**
   * Activa/desactiva typing lock para un agente
   * NO causa re-renders, solo actualiza el estado interno
   */
  setTypingLock(agent: AgentType, value: boolean): void {
    const previousValue = this.typingLockState[agent];
    
    // Solo actualizar si cambió el valor
    if (previousValue !== value) {
      this.typingLockState[agent] = value;
      
      // Notificar a todos los suscriptores
      this.typingLockSubscribers[agent].forEach(callback => {
        try {
          callback(value);
        } catch (error) {
          console.error(`Error en callback de typingLock para ${agent}:`, error);
        }
      });
      
      console.log(`[TypingStore] setTypingLock(${agent}, ${value})`);
    }
  }

  /**
   * Obtiene el estado actual de typingLock sin causar re-renders
   */
  getTypingLock(agent: AgentType): boolean {
    return this.typingLockState[agent];
  }

  /**
   * Suscribe a cambios de typingLock para un agente
   * Retorna función de unsubscribe
   */
  subscribeTypingLock(agent: AgentType, callback: TypingLockCallback): () => void {
    this.typingLockSubscribers[agent].add(callback);
    
    // Llamar inmediatamente con el valor actual
    callback(this.typingLockState[agent]);
    
    // Retornar función de unsubscribe
    return () => {
      this.typingLockSubscribers[agent].delete(callback);
    };
  }

  /**
   * Resetea el estado de typing y typingLock para un agente
   */
  reset(agent: AgentType): void {
    this.setTyping(agent, false);
    this.setTypingLock(agent, false);
  }

  /**
   * Resetea el estado de todos los agentes
   */
  resetAll(): void {
    (['pm', 'architect', 'developer'] as AgentType[]).forEach(agent => {
      this.reset(agent);
    });
  }

  /**
   * Obtiene el estado completo de typing (para debugging)
   */
  getState(): {
    typing: Record<AgentType, boolean>;
    typingLock: Record<AgentType, boolean>;
  } {
    return {
      typing: { ...this.typingState },
      typingLock: { ...this.typingLockState },
    };
  }
}

// Singleton - una sola instancia global
export const typingStore = new TypingStore();

