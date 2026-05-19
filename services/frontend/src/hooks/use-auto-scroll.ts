import { useEffect, useRef, useCallback } from 'react';

interface UseAutoScrollOptions {
  /**
   * Si debe hacer scroll automático cuando se agregan nuevos elementos
   */
  autoScroll?: boolean;
  /**
   * Comportamiento del scroll: 'smooth' para animación fluida, 'instant' para inmediato
   */
  behavior?: ScrollBehavior;
  /**
   * Offset desde el final del contenedor
   */
  offset?: number;
  /**
   * Si debe hacer scroll solo si el usuario ya está cerca del final
   */
  scrollOnlyIfNearBottom?: boolean;
  /**
   * Umbral de distancia desde el final para considerar "cerca del final" (en píxeles)
   */
  nearBottomThreshold?: number;
}

interface UseAutoScrollReturn {
  /**
   * Ref que debe asignarse al contenedor scrolleable
   */
  scrollRef: React.RefObject<HTMLDivElement | null>;
  /**
   * Función para hacer scroll manual al final
   */
  scrollToBottom: () => void;
  /**
   * Función para verificar si está cerca del final
   */
  isNearBottom: () => boolean;
}

/**
 * Hook para manejar scroll automático en contenedores de chat
 * 
 * @param dependencies - Array de dependencias que cuando cambien, activarán el scroll automático
 * @param options - Opciones de configuración del scroll
 * @returns Objeto con ref, funciones de control y estado
 */
export function useAutoScroll(
  dependencies: React.DependencyList = [],
  options: UseAutoScrollOptions = {}
): UseAutoScrollReturn {
  const {
    autoScroll = true,
    behavior = 'smooth',
    offset = 0,
    scrollOnlyIfNearBottom = true,
    nearBottomThreshold = 100
  } = options;

  const scrollRef = useRef<HTMLDivElement>(null);
  const isUserScrollingRef = useRef(false);
  const scrollTimeoutRef = useRef<NodeJS.Timeout | null>(null);

  /**
   * Obtiene el elemento viewport real (para Radix UI ScrollArea)
   */
  const getViewportElement = useCallback((): HTMLElement | null => {
    const element = scrollRef.current;
    if (!element) return null;
    
    // Para Radix UI ScrollArea, el viewport es el primer hijo
    const viewport = element.querySelector('[data-radix-scroll-area-viewport]') as HTMLElement;
    return viewport || element;
  }, []);

  /**
   * Verifica si el usuario está cerca del final del scroll
   */
  const isNearBottom = useCallback((): boolean => {
    const element = getViewportElement();
    if (!element) return false;

    const { scrollTop, scrollHeight, clientHeight } = element;
    const distanceFromBottom = scrollHeight - scrollTop - clientHeight;
    
    return distanceFromBottom <= nearBottomThreshold;
  }, [nearBottomThreshold, getViewportElement]);

  /**
   * Hace scroll al final del contenedor
   */
  const scrollToBottom = useCallback(() => {
    const element = getViewportElement();
    if (!element) return;

    const scrollHeight = element.scrollHeight;
    // Usar scrollHeight para llegar al final absoluto
    const targetScrollTop = scrollHeight;

    // Usar scrollTop directamente para mejor compatibilidad
    if (behavior === 'smooth') {
      element.scrollTo({
        top: targetScrollTop,
        behavior: 'smooth'
      });
    } else {
      element.scrollTop = targetScrollTop;
    }
  }, [behavior, getViewportElement]);

  /**
   * Maneja el scroll automático cuando cambian las dependencias
   */
  useEffect(() => {
    if (!autoScroll) return;

    // Si está configurado para hacer scroll solo si está cerca del final
    if (scrollOnlyIfNearBottom && !isNearBottom()) {
      return;
    }

    // Pequeño delay para asegurar que el DOM se haya actualizado
    const timeoutId = setTimeout(() => {
      scrollToBottom();
    }, 50);

    return () => clearTimeout(timeoutId);
  }, dependencies);

  /**
   * Detecta cuando el usuario está haciendo scroll manual
   */
  useEffect(() => {
    const element = getViewportElement();
    if (!element) return;

    const handleScroll = () => {
      isUserScrollingRef.current = true;
      
      // Limpiar timeout anterior
      if (scrollTimeoutRef.current) {
        clearTimeout(scrollTimeoutRef.current);
      }
      
      // Resetear flag después de un tiempo sin scroll
      scrollTimeoutRef.current = setTimeout(() => {
        isUserScrollingRef.current = false;
      }, 1000);
    };

    element.addEventListener('scroll', handleScroll, { passive: true });

    return () => {
      element.removeEventListener('scroll', handleScroll);
      if (scrollTimeoutRef.current) {
        clearTimeout(scrollTimeoutRef.current);
      }
    };
  }, [getViewportElement]);

  return {
    scrollRef,
    scrollToBottom,
    isNearBottom
  };
}
