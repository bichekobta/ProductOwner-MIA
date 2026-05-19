'use client';

import { useState, useRef, useEffect, useCallback } from 'react';
import {
  Dialog,
  DialogContent,
  DialogHeader,
  DialogTitle,
} from '@/components/ui/dialog';
import { Button } from '@/components/ui/button';
import { ZoomIn, ZoomOut, RotateCcw, Maximize2 } from 'lucide-react';
import MermaidViewer from '@/components/ui/MermaidViewer';

interface DiagramZoomModalProps {
  isOpen: boolean;
  onClose: () => void;
  diagramCode: string;
  diagramTitle: string;
}

export default function DiagramZoomModal({
  isOpen,
  onClose,
  diagramCode,
  diagramTitle,
}: DiagramZoomModalProps) {
  const [zoomLevel, setZoomLevel] = useState(1);
  const containerRef = useRef<HTMLDivElement>(null);
  const scrollContainerRef = useRef<HTMLDivElement>(null);

  // Funciones de zoom
  const handleZoomIn = useCallback(() => {
    setZoomLevel((prev) => Math.min(prev + 0.25, 5)); // Máximo 5x
  }, []);

  const handleZoomOut = useCallback(() => {
    setZoomLevel((prev) => Math.max(prev - 0.25, 0.25)); // Mínimo 0.25x
  }, []);

  const handleResetZoom = useCallback(() => {
    setZoomLevel(1);
    // Resetear scroll al centro
    if (scrollContainerRef.current) {
      scrollContainerRef.current.scrollLeft = 0;
      scrollContainerRef.current.scrollTop = 0;
    }
  }, []);

  const handleFitToScreen = useCallback(() => {
    if (!scrollContainerRef.current || !containerRef.current) {
      setZoomLevel(1);
      return;
    }

    // Esperar a que el SVG esté renderizado
    setTimeout(() => {
      const svgElement = containerRef.current?.querySelector('svg');
      if (!svgElement || !scrollContainerRef.current) {
        setZoomLevel(1);
        return;
      }

      const svgRect = svgElement.getBoundingClientRect();
      const containerRect = scrollContainerRef.current.getBoundingClientRect();

      // Calcular el zoom para ajustar (con margen de seguridad)
      const scaleX = (containerRect.width - 100) / svgRect.width;
      const scaleY = (containerRect.height - 100) / svgRect.height;
      const newScale = Math.min(scaleX, scaleY, 1.5); // Máximo 1.5x para fit

      setZoomLevel(Math.max(0.25, newScale)); // No menos de 0.25x
    }, 100);
  }, []);

  // Reset zoom cuando se abre/cierra el modal
  useEffect(() => {
    if (isOpen) {
      setZoomLevel(1); // Siempre empezar en 100%
    }
  }, [isOpen]);

  // Manejar zoom con rueda del mouse (Ctrl + Scroll)
  useEffect(() => {
    const handleWheel = (e: Event) => {
      const wheelEvent = e as WheelEvent;
      if (wheelEvent.ctrlKey || wheelEvent.metaKey) {
        wheelEvent.preventDefault();
        if (wheelEvent.deltaY < 0) {
          handleZoomIn();
        } else {
          handleZoomOut();
        }
      }
    };

    if (isOpen && scrollContainerRef.current) {
      const container = scrollContainerRef.current;
      container.addEventListener('wheel', handleWheel, { passive: false });
      return () => {
        container.removeEventListener('wheel', handleWheel);
      };
    }
  }, [isOpen, handleZoomIn, handleZoomOut]);

  return (
    <Dialog open={isOpen} onOpenChange={onClose}>
      <DialogContent className="max-w-[98vw] max-h-[98vh] w-full h-full flex flex-col p-0">
        <DialogHeader className="px-6 py-4 border-b shrink-0">
          <div className="flex items-center justify-between">
            <DialogTitle className="text-xl font-semibold">
              {diagramTitle}
            </DialogTitle>
            <div className="flex items-center gap-2">
              {/* Controles de zoom */}
              <div className="flex items-center gap-1 bg-muted rounded-lg p-1">
                <Button
                  variant="ghost"
                  size="sm"
                  onClick={handleZoomOut}
                  disabled={zoomLevel <= 0.25}
                  className="h-8 w-8 p-0"
                  title="Alejar (Zoom Out)"
                >
                  <ZoomOut className="w-4 h-4" />
                </Button>
                <span className="text-xs font-mono text-muted-foreground min-w-[3.5rem] text-center">
                  {Math.round(zoomLevel * 100)}%
                </span>
                <Button
                  variant="ghost"
                  size="sm"
                  onClick={handleZoomIn}
                  disabled={zoomLevel >= 5}
                  className="h-8 w-8 p-0"
                  title="Acercar (Zoom In)"
                >
                  <ZoomIn className="w-4 h-4" />
                </Button>
                <Button
                  variant="ghost"
                  size="sm"
                  onClick={handleResetZoom}
                  className="h-8 w-8 p-0"
                  title="Restablecer zoom (100%)"
                >
                  <RotateCcw className="w-4 h-4" />
                </Button>
                <Button
                  variant="ghost"
                  size="sm"
                  onClick={handleFitToScreen}
                  className="h-8 w-8 p-0"
                  title="Ajustar a pantalla completa"
                >
                  <Maximize2 className="w-4 h-4" />
                </Button>
              </div>
            </div>
          </div>
        </DialogHeader>

        {/* Contenedor con scroll para el diagrama con zoom */}
        <div 
          ref={scrollContainerRef}
          className="flex-1 overflow-auto bg-muted/20"
          style={{
            // Asegurar scroll suave
            scrollBehavior: 'smooth',
          }}
        >
          {/* Contenedor interno que se expande con el zoom */}
          <div 
            className="min-w-full min-h-full p-8 flex items-center justify-center"
            style={{
              // El contenedor interno crece proporcionalmente al zoom
              width: `${Math.max(100, zoomLevel * 100)}%`,
              minHeight: `${Math.max(100, zoomLevel * 100)}%`,
            }}
          >
            <div
              ref={containerRef}
              style={{
                transform: `scale(${zoomLevel})`,
                transformOrigin: 'center center',
                transition: 'transform 0.2s ease-out',
              }}
              className="inline-block"
            >
              <div className="bg-background rounded-lg border shadow-lg p-6">
                <MermaidViewer code={diagramCode} />
              </div>
            </div>
          </div>
        </div>
      </DialogContent>
    </Dialog>
  );
}

