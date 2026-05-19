/**
 * Hook personalizado para suscribirse al estado de typing desde el store global
 * 
 * Este hook NO causa re-renders innecesarios y mantiene el estado sincronizado
 * con el store global no reactivo.
 */

import { useState, useEffect } from 'react';
import { AgentType } from '@/types/agent-types';
import { typingStore } from '@/store/typing-store';

/**
 * Hook para obtener el estado de typing de un agente
 * 
 * @param agent - El agente del cual obtener el estado de typing
 * @returns El estado actual de typing (true/false)
 */
export function useTyping(agent: AgentType): boolean {
  const [isTyping, setIsTyping] = useState<boolean>(() => {
    // Inicializar con el valor actual del store
    return typingStore.getTyping(agent);
  });

  useEffect(() => {
    // Suscribirse a cambios en el store
    const unsubscribe = typingStore.subscribeTyping(agent, (value) => {
      setIsTyping(value);
    });

    // Cleanup: desuscribirse cuando el componente se desmonte
    return unsubscribe;
  }, [agent]);

  return isTyping;
}

