'use client';

import { Network } from 'lucide-react';
import { useEffect } from 'react';

interface DiagramGenerationOverlayProps {
  isVisible: boolean;
}

export default function DiagramGenerationOverlay({ isVisible }: DiagramGenerationOverlayProps) {
  // 🔥 Debug log para verificar que el componente recibe isVisible
  useEffect(() => {
    console.log(`🔍 [DiagramGenerationOverlay] isVisible=${isVisible}`);
  }, [isVisible]);

  // 🔥 Bloquear scroll y interacciones cuando el overlay está visible
  useEffect(() => {
    if (isVisible) {
      console.log('📵 [DiagramGenerationOverlay] Bloqueando scroll y interacciones');
      // Bloquear scroll del body
      document.body.style.overflow = 'hidden';
      // Prevenir selección de texto
      document.body.style.userSelect = 'none';
      
      return () => {
        console.log('✅ [DiagramGenerationOverlay] Restaurando scroll y interacciones');
        // Restaurar cuando el overlay se oculta
        document.body.style.overflow = '';
        document.body.style.userSelect = '';
      };
    }
  }, [isVisible]);

  if (!isVisible) {
    return null;
  }
  
  console.log('🎨 [DiagramGenerationOverlay] Renderizando overlay visible');

  return (
    <div 
      className="fixed inset-0 z-[9999] flex items-center justify-center bg-background/95 backdrop-blur-sm"
      style={{ 
        pointerEvents: 'auto',
        userSelect: 'none',
        touchAction: 'none', // Bloquear gestos táctiles
      }}
      onClick={(e) => {
        // Prevenir cualquier interacción
        e.preventDefault();
        e.stopPropagation();
      }}
      onContextMenu={(e) => {
        // Prevenir menú contextual
        e.preventDefault();
        e.stopPropagation();
      }}
      onKeyDown={(e) => {
        // Prevenir teclas de acceso rápido
        e.preventDefault();
        e.stopPropagation();
      }}
      role="dialog"
      aria-modal="true"
      aria-labelledby="diagram-generation-title"
      aria-describedby="diagram-generation-description"
    >
      <div className="flex flex-col items-center justify-center space-y-6 p-8">
        {/* Spinner animado */}
        <div className="relative">
          <div className="w-20 h-20 border-4 border-green-500/20 border-t-green-500 rounded-full animate-spin" />
          <div className="absolute inset-0 flex items-center justify-center">
            <Network className="w-8 h-8 text-green-500" />
          </div>
        </div>
        
        {/* Texto informativo */}
        <div className="text-center space-y-3 max-w-md">
          <h3 
            id="diagram-generation-title"
            className="text-2xl font-bold text-foreground"
          >
            Generando Diagramas de Arquitectura
          </h3>
          <p 
            id="diagram-generation-description"
            className="text-base text-muted-foreground leading-relaxed"
          >
            Por favor espera mientras genero los diagramas. Esto puede tomar unos momentos...
          </p>
        </div>
        
        {/* Indicador de progreso visual */}
        <div className="w-64 h-1 bg-muted rounded-full overflow-hidden">
          <div 
            className="h-full bg-green-500 rounded-full animate-pulse" 
            style={{ width: '60%' }} 
          />
        </div>
      </div>
    </div>
  );
}

