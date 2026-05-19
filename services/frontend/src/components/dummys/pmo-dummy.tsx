"use client";

import { useState, useEffect, useRef } from "react";
import { motion, AnimatePresence } from "framer-motion";
import { cn } from "@/lib/utils";


// Referencia global para Mermaid (se carga bajo demanda)
let mermaid: any = null; // Cambiado de 'unknown' a 'any'

const pmoAnalysisSteps = [
  {
    step: 0,
    title: "Analizando documentos",
    description: "Revisando requerimientos y especificaciones técnicas",
    isAnalysis: true
  },
  {
    step: 1,
    title: "Identificando actores",
    description: "Detectando usuarios, sistemas y componentes clave",
    isAnalysis: true
  },
  {
    step: 2,
    title: "Mapeando interacciones",
    description: "Definiendo flujos de comunicación y dependencias",
    isAnalysis: true
  },
  {
    step: 3,
    title: "Pensando...",
    description: "Estructurando el diagrama de secuencia óptimo",
    isAnalysis: true
  }
];

const sequenceSteps = [
  {
    step: 1,
    title: "Inicio del proceso",
    description: "El usuario inicia la solicitud",
    diagram: `sequenceDiagram
    participant U as Usuario
    Note over U: Preparando solicitud...`
  },
  {
    step: 2,
    title: "Envío de solicitud",
    description: "Usuario envía datos al sistema",
    diagram: `sequenceDiagram
    participant U as Usuario
    participant S as Sistema
    Note over U: Preparando solicitud...
    U->>S: Envía solicitud
    Note over S: Recibiendo datos...`
  },
  {
    step: 3,
    title: "Consulta a base de datos",
    description: "Sistema valida credenciales",
    diagram: `sequenceDiagram
    participant U as Usuario
    participant S as Sistema
    participant BD as Base de Datos
    Note over U: Preparando solicitud...
    U->>S: Envía solicitud
    Note over S: Recibiendo datos...
    S->>BD: Consulta datos
    Note over BD: Validando credenciales...`
  },
  {
    step: 4,
    title: "Respuesta de BD",
    description: "Base de datos retorna información",
    diagram: `sequenceDiagram
    participant U as Usuario
    participant S as Sistema
    participant BD as Base de Datos
    Note over U: Preparando solicitud...
    U->>S: Envía solicitud
    Note over S: Recibiendo datos...
    S->>BD: Consulta datos
    Note over BD: Validando credenciales...
    BD->>S: Retorna información
    Note over S: Procesando respuesta...`
  },
  {
    step: 5,
    title: "Consulta API externa",
    description: "Sistema solicita datos adicionales",
    diagram: `sequenceDiagram
    participant U as Usuario
    participant S as Sistema
    participant BD as Base de Datos
    participant API as API Externa
    Note over U: Preparando solicitud...
    U->>S: Envía solicitud
    Note over S: Recibiendo datos...
    S->>BD: Consulta datos
    Note over BD: Validando credenciales...
    BD->>S: Retorna información
    Note over S: Procesando respuesta...
    S->>API: Solicita datos externos
    Note over API: Procesando solicitud...`
  },
  {
    step: 6,
    title: "Respuesta final",
    description: "Proceso completado exitosamente",
    diagram: `sequenceDiagram
    participant U as Usuario
    participant S as Sistema
    participant BD as Base de Datos
    participant API as API Externa
    Note over U: Preparando solicitud...
    U->>S: Envía solicitud
    Note over S: Recibiendo datos...
    S->>BD: Consulta datos
    Note over BD: Validando credenciales...
    BD->>S: Retorna información
    Note over S: Procesando respuesta...
    S->>API: Solicita datos externos
    Note over API: Procesando solicitud...
    API->>S: Respuesta con datos
    Note over S: Integrando información...
    S->>U: Entrega resultado final
    Note over U: ¡Proceso completado!`
  }
];


interface PODummyProps {
  onComplete: () => void;
}

export const PODummy = ({ onComplete }: PODummyProps) => {
  const [currentStep, setCurrentStep] = useState(0);
  const [isPlaying, setIsPlaying] = useState(true);
  const [isMermaidReady, setIsMermaidReady] = useState(false);
  const [isMermaidLoading, setIsMermaidLoading] = useState(false);
  const mermaidRef = useRef<HTMLDivElement>(null);

  // Total de pasos combinando análisis + diagrama
  const totalSteps = pmoAnalysisSteps.length + sequenceSteps.length;

  // Determinar fase actual basado solo en currentStep para evitar inconsistencias
  const isInAnalysisPhase = currentStep < pmoAnalysisSteps.length;

  // Cargar Mermaid solo cuando se necesite (en fase de diagrama)
  useEffect(() => {
    // Solo cargar si estamos llegando a la fase de diagrama y aún no está cargado
    if (!isInAnalysisPhase && !mermaid && !isMermaidLoading && typeof window !== "undefined") {
      setIsMermaidLoading(true);

      import("mermaid").then((m) => {
        mermaid = m.default;
        mermaid.initialize({
          startOnLoad: false,
          theme: "dark",
          themeVariables: {
            primaryColor: "#10b981",
            primaryTextColor: "#ffffff",
            primaryBorderColor: "#059669",
            lineColor: "#6b7280",
            secondaryColor: "#374151",
            tertiaryColor: "#1f2937",
            background: "transparent",
            mainBkg: "#1f2937",
            secondBkg: "#374151",
            tertiaryBkg: "#4b5563"
          },
          sequence: {
            diagramMarginX: 20,
            diagramMarginY: 20,
            actorMargin: 50,
            width: 120,
            height: 50,
            boxMargin: 10,
            boxTextMargin: 5,
            noteMargin: 10,
            messageMargin: 35,
            mirrorActors: false,
            bottomMarginAdj: 1,
            useMaxWidth: true,
            rightAngles: false,
            showSequenceNumbers: false
          }
        });

        setIsMermaidReady(true);
        setIsMermaidLoading(false);
      }).catch((error) => {
        console.error('Error loading Mermaid:', error);
        setIsMermaidLoading(false);
      });
    }
  }, [isInAnalysisPhase, isMermaidLoading]);

  // Renderizar diagrama cuando cambie el paso o Mermaid esté listo (solo en fase de diagrama)
  useEffect(() => {
    if (!mermaidRef.current) return;

    // Si estamos en fase de análisis, limpiar el contenido del diagrama
    if (isInAnalysisPhase) {
      mermaidRef.current.innerHTML = '';
      return;
    }

    // Si no hay Mermaid listo, no renderizar
    if (!isMermaidReady) return;

    const renderDiagram = async () => {
      try {
        const diagramStep = currentStep - pmoAnalysisSteps.length;
        const currentStepData = sequenceSteps[diagramStep];

        if (!currentStepData || diagramStep < 0) {
          if (mermaidRef.current) {
            mermaidRef.current.innerHTML = '';
          }
          return;
        }

        // Limpiar contenido anterior
        if (mermaidRef.current) {
          mermaidRef.current.innerHTML = '';
        }

        // Generar ID único para evitar conflictos
        const diagramId = `mermaid-diagram-${Date.now()}-${diagramStep}`;

        // Renderizar nuevo diagrama
        const { svg } = await mermaid.render(diagramId, currentStepData.diagram);

        if (mermaidRef.current) {
          mermaidRef.current.innerHTML = svg;
        }
      } catch (error) {
        console.error('Error rendering mermaid diagram:', error);
        // Fallback: mostrar mensaje de error
        if (mermaidRef.current) {
          const diagramStep = currentStep - pmoAnalysisSteps.length;
          mermaidRef.current.innerHTML = `
            <div class="flex items-center justify-center h-64 text-muted-foreground">
              <div class="text-center">
                <p class="text-sm">Error renderizando diagrama</p>
                <p class="text-xs mt-1">${sequenceSteps[diagramStep]?.title || 'Paso no encontrado'}</p>
              </div>
            </div>
          `;
        }
      }
    };

    renderDiagram();
  }, [currentStep, isMermaidReady, isInAnalysisPhase, pmoAnalysisSteps.length]);

  // Animación automática con manejo de fases
  useEffect(() => {
    if (!isPlaying) return;

    const timer = setTimeout(() => {
      setCurrentStep(prev => {
        const nextStep = prev + 1;

        // Si llegamos al final de todo el ciclo, pausar en el último diagrama
        if (nextStep >= totalSteps) {
          setIsPlaying(false); // Pausar automáticamente
          // Llamar a onComplete cuando termine el dummy
          if (onComplete) {
            setTimeout(() => {
              onComplete();
            }, 3000); // Esperar 3 segundos para que se vea el diagrama final
          }
          return totalSteps - 1; // Mantener en el último paso del diagrama
        }

        return nextStep;
      });
    }, isInAnalysisPhase ? 2000 : 2500);

    return () => clearTimeout(timer);
  }, [currentStep, isPlaying, isInAnalysisPhase, totalSteps]);

  const handlePlayPause = () => {
    setIsPlaying(!isPlaying);
  };

  const handleReset = () => {
    setCurrentStep(0);
    setIsPlaying(true);
  };

  const handleStepClick = (step: number) => {
    setCurrentStep(step);
    setIsPlaying(false);
  };

  // Obtener información del paso actual
  const getCurrentStepInfo = () => {
    if (isInAnalysisPhase) {
      return pmoAnalysisSteps[currentStep];
    } else {
      const diagramStep = currentStep - pmoAnalysisSteps.length;
      return sequenceSteps[diagramStep];
    }
  };

  return (
    <motion.div 
      className="h-full bg-background flex flex-col items-center justify-center p-6 overflow-hidden"
      initial={{ opacity: 0 }}
      animate={{ opacity: 1 }}
      transition={{ duration: 0.3 }}
    >
      <div className="w-full max-w-5xl">
        <AnimatePresence mode="wait">
          {isInAnalysisPhase ? (
            /* FASE DE ANÁLISIS - Solo estados */
            <motion.div
              key="analysis-phase"
              initial={{ opacity: 0, y: 20 }}
              animate={{ opacity: 1, y: 0 }}
              exit={{ opacity: 0, y: -20 }}
              transition={{ duration: 0.4, ease: "easeInOut" }}
            >
              {/* Contenedor de análisis centrado */}
              <div className="flex flex-col items-center justify-center min-h-[500px]">
                <div className="text-center space-y-8">
                  {/* Icono animado de análisis */}
                  <motion.div 
                    className="relative"
                    initial={{ scale: 0.8, opacity: 0 }}
                    animate={{ scale: 1, opacity: 1 }}
                    transition={{ duration: 0.5, ease: "easeOut" }}
                  >
                    <div className="w-32 h-32 border-4 border-emerald-400/20 border-t-emerald-400 rounded-full animate-spin mx-auto" />
                    <div className="absolute inset-0 flex items-center justify-center">
                      <div className="w-16 h-16 bg-emerald-500/20 rounded-full flex items-center justify-center">
                        <div className="w-4 h-4 bg-emerald-400 rounded-full animate-pulse" />
                      </div>
                    </div>
                  </motion.div>

                  {/* Texto de análisis */}
                  <motion.div 
                    className="space-y-3"
                    initial={{ opacity: 0, y: 20 }}
                    animate={{ opacity: 1, y: 0 }}
                    transition={{ duration: 0.4, ease: "easeOut", delay: 0.2 }}
                  >
                    <h3 className="text-2xl font-semibold text-emerald-400">
                      {getCurrentStepInfo()?.title}
                    </h3>
                    <p className="text-muted-foreground max-w-lg text-lg">
                      {getCurrentStepInfo()?.description}
                    </p>
                  </motion.div>

                  {/* Indicador de progreso */}
                  <motion.div 
                    className="flex justify-center space-x-3"
                    initial={{ opacity: 0, y: 20 }}
                    animate={{ opacity: 1, y: 0 }}
                    transition={{ duration: 0.4, ease: "easeOut", delay: 0.3 }}
                  >
                    {pmoAnalysisSteps.map((_, index) => (
                      <motion.div
                        key={index}
                        className={cn(
                          "w-3 h-3 rounded-full transition-all duration-300",
                          index === currentStep
                            ? "bg-emerald-400 scale-125 shadow-lg shadow-emerald-400/50"
                            : index < currentStep
                            ? "bg-emerald-400/60"
                            : "bg-emerald-400/20"
                        )}
                        initial={{ scale: 0 }}
                        animate={{ scale: index === currentStep ? 1.25 : 1 }}
                        transition={{ 
                          duration: 0.3, 
                          delay: index * 0.1,
                          ease: "easeOut"
                        }}
                      />
                    ))}
                  </motion.div>
                </div>
              </div>
            </motion.div>
          ) : (
            /* FASE DE DIAGRAMA - Pantalla completa */
            <motion.div
              key="diagram-phase"
              initial={{ opacity: 0, scale: 0.95 }}
              animate={{ opacity: 1, scale: 1 }}
              exit={{ opacity: 0, scale: 0.95 }}
              transition={{ duration: 0.5, ease: "easeInOut" }}
            >
              {/* Contenedor del diagrama */}
              <motion.div 
                className="relative bg-background/50 border border-emerald-500/20 rounded-lg p-6 backdrop-blur-sm min-h-[500px] overflow-hidden"
                initial={{ opacity: 0, y: 20 }}
                animate={{ opacity: 1, y: 0 }}
                transition={{ duration: 0.4, ease: "easeOut", delay: 0.1 }}
              >
                <div className="flex items-center justify-center min-h-[420px]">
                  {isMermaidLoading ? (
                    <motion.div 
                      className="flex items-center justify-center text-muted-foreground"
                      initial={{ opacity: 0 }}
                      animate={{ opacity: 1 }}
                      transition={{ duration: 0.3 }}
                    >
                      <div className="text-center">
                        <div className="animate-spin w-6 h-6 border-2 border-emerald-400 border-t-transparent rounded-full mx-auto mb-2" />
                        <p className="text-sm">Cargando Mermaid...</p>
                      </div>
                    </motion.div>
                  ) : !isMermaidReady ? (
                    <motion.div 
                      className="flex items-center justify-center text-muted-foreground"
                      initial={{ opacity: 0 }}
                      animate={{ opacity: 1 }}
                      transition={{ duration: 0.3 }}
                    >
                      <div className="text-center">
                        <div className="animate-pulse w-6 h-6 border-2 border-emerald-400/50 rounded-full mx-auto mb-2" />
                        <p className="text-sm">Preparando diagrama...</p>
                      </div>
                    </motion.div>
                  ) : (
                    <motion.div
                      ref={mermaidRef}
                      className="w-full h-full flex items-center justify-center [&_svg]:max-w-full [&_svg]:h-auto [&_svg]:max-h-[380px]"
                      style={{
                        filter: "brightness(1.2) contrast(1.1)"
                      }}
                      initial={{ opacity: 0, scale: 0.9 }}
                      animate={{ opacity: 1, scale: 1 }}
                      transition={{ duration: 0.5, ease: "easeOut" }}
                    />
                  )}
                </div>
              </motion.div>

              {/* Título del diagrama - debajo de la card */}
              <motion.div 
                className="text-center mt-6"
                initial={{ opacity: 0, y: 20 }}
                animate={{ opacity: 1, y: 0 }}
                transition={{ duration: 0.4, ease: "easeOut", delay: 0.2 }}
              >
                <h2 className="text-xl font-semibold bg-gradient-to-r from-foreground via-emerald-500 to-foreground bg-clip-text text-transparent animate-[shimmer_4s_ease-in-out_infinite] bg-[length:200%_100%]">
                  Generando Diagrama de Secuencia
                </h2>
              </motion.div>
            </motion.div>
          )}
        </AnimatePresence>
      </div>
    </motion.div>
  );
};