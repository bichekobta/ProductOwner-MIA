"use client";

import { useState, useEffect, useRef } from "react";
import { motion, AnimatePresence } from "framer-motion";
import { cn } from "@/lib/utils";

// Referencia global para Mermaid (se carga bajo demanda)
let mermaid: any = null; // Cambiado de 'unknown' a 'any'

const architectAnalysisSteps = [
  {
    step: 0,
    title: "Analizando requerimientos",
    description: "Revisando especificaciones funcionales y no funcionales",
    isAnalysis: true
  },
  {
    step: 1,
    title: "Identificando componentes",
    description: "Detectando servicios, bases de datos y APIs necesarias",
    isAnalysis: true
  },
  {
    step: 2,
    title: "Definiendo capas",
    description: "Estructurando la arquitectura en capas lógicas",
    isAnalysis: true
  },
  {
    step: 3,
    title: "Mapeando dependencias",
    description: "Estableciendo relaciones entre componentes del sistema",
    isAnalysis: true
  },
  {
    step: 4,
    title: "Pensando...",
    description: "Diseñando la arquitectura óptima del sistema",
    isAnalysis: true
  }
];

const architectureSteps = [
  {
    step: 1,
    title: "Capa de Presentación",
    description: "Interfaz de usuario y componentes frontend",
    diagram: `graph TB
    subgraph "Frontend Layer"
        UI[User Interface]
        UX[User Experience]
    end
    
    style UI fill:#3b82f6,stroke:#1e40af,color:#fff
    style UX fill:#3b82f6,stroke:#1e40af,color:#fff`
  },
  {
    step: 2,
    title: "Capa de API Gateway",
    description: "Punto de entrada y enrutamiento de peticiones",
    diagram: `graph TB
    subgraph "Frontend Layer"
        UI[User Interface]
        UX[User Experience]
    end
    
    subgraph "API Gateway"
        GW[Gateway]
        LB[Load Balancer]
    end
    
    UI --> GW
    UX --> GW
    GW --> LB
    
    style UI fill:#3b82f6,stroke:#1e40af,color:#fff
    style UX fill:#3b82f6,stroke:#1e40af,color:#fff
    style GW fill:#10b981,stroke:#059669,color:#fff
    style LB fill:#10b981,stroke:#059669,color:#fff`
  },
  {
    step: 3,
    title: "Capa de Servicios",
    description: "Microservicios y lógica de negocio",
    diagram: `graph TB
    subgraph "Frontend Layer"
        UI[User Interface]
        UX[User Experience]
    end
    
    subgraph "API Gateway"
        GW[Gateway]
        LB[Load Balancer]
    end
    
    subgraph "Services Layer"
        AUTH[Auth Service]
        USER[User Service]
        DATA[Data Service]
    end
    
    UI --> GW
    UX --> GW
    GW --> LB
    LB --> AUTH
    LB --> USER
    LB --> DATA
    
    style UI fill:#3b82f6,stroke:#1e40af,color:#fff
    style UX fill:#3b82f6,stroke:#1e40af,color:#fff
    style GW fill:#10b981,stroke:#059669,color:#fff
    style LB fill:#10b981,stroke:#059669,color:#fff
    style AUTH fill:#f59e0b,stroke:#d97706,color:#fff
    style USER fill:#f59e0b,stroke:#d97706,color:#fff
    style DATA fill:#f59e0b,stroke:#d97706,color:#fff`
  },
  {
    step: 4,
    title: "Capa de Datos",
    description: "Bases de datos y almacenamiento persistente",
    diagram: `graph TB
    subgraph "Frontend Layer"
        UI[User Interface]
        UX[User Experience]
    end
    
    subgraph "API Gateway"
        GW[Gateway]
        LB[Load Balancer]
    end
    
    subgraph "Services Layer"
        AUTH[Auth Service]
        USER[User Service]
        DATA[Data Service]
    end
    
    subgraph "Data Layer"
        PG[(PostgreSQL)]
        REDIS[(Redis Cache)]
        S3[(Object Storage)]
    end
    
    UI --> GW
    UX --> GW
    GW --> LB
    LB --> AUTH
    LB --> USER
    LB --> DATA
    AUTH --> PG
    USER --> PG
    DATA --> PG
    AUTH --> REDIS
    USER --> REDIS
    DATA --> S3
    
    style UI fill:#3b82f6,stroke:#1e40af,color:#fff
    style UX fill:#3b82f6,stroke:#1e40af,color:#fff
    style GW fill:#10b981,stroke:#059669,color:#fff
    style LB fill:#10b981,stroke:#059669,color:#fff
    style AUTH fill:#f59e0b,stroke:#d97706,color:#fff
    style USER fill:#f59e0b,stroke:#d97706,color:#fff
    style DATA fill:#f59e0b,stroke:#d97706,color:#fff
    style PG fill:#8b5cf6,stroke:#7c3aed,color:#fff
    style REDIS fill:#ef4444,stroke:#dc2626,color:#fff
    style S3 fill:#06b6d4,stroke:#0891b2,color:#fff`
  },
  {
    step: 5,
    title: "Capa de Infraestructura",
    description: "Contenedores, orquestación y monitoreo",
    diagram: `graph TB
    subgraph "Frontend Layer"
        UI[User Interface]
        UX[User Experience]
    end
    
    subgraph "API Gateway"
        GW[Gateway]
        LB[Load Balancer]
    end
    
    subgraph "Services Layer"
        AUTH[Auth Service]
        USER[User Service]
        DATA[Data Service]
    end
    
    subgraph "Data Layer"
        PG[(PostgreSQL)]
        REDIS[(Redis Cache)]
        S3[(Object Storage)]
    end
    
    subgraph "Infrastructure"
        K8S[Kubernetes]
        MON[Monitoring]
        LOG[Logging]
    end
    
    UI --> GW
    UX --> GW
    GW --> LB
    LB --> AUTH
    LB --> USER
    LB --> DATA
    AUTH --> PG
    USER --> PG
    DATA --> PG
    AUTH --> REDIS
    USER --> REDIS
    DATA --> S3
    
    K8S -.-> AUTH
    K8S -.-> USER
    K8S -.-> DATA
    MON -.-> AUTH
    MON -.-> USER
    MON -.-> DATA
    LOG -.-> AUTH
    LOG -.-> USER
    LOG -.-> DATA
    
    style UI fill:#3b82f6,stroke:#1e40af,color:#fff
    style UX fill:#3b82f6,stroke:#1e40af,color:#fff
    style GW fill:#10b981,stroke:#059669,color:#fff
    style LB fill:#10b981,stroke:#059669,color:#fff
    style AUTH fill:#f59e0b,stroke:#d97706,color:#fff
    style USER fill:#f59e0b,stroke:#d97706,color:#fff
    style DATA fill:#f59e0b,stroke:#d97706,color:#fff
    style PG fill:#8b5cf6,stroke:#7c3aed,color:#fff
    style REDIS fill:#ef4444,stroke:#dc2626,color:#fff
    style S3 fill:#06b6d4,stroke:#0891b2,color:#fff
    style K8S fill:#6b7280,stroke:#4b5563,color:#fff
    style MON fill:#6b7280,stroke:#4b5563,color:#fff
    style LOG fill:#6b7280,stroke:#4b5563,color:#fff`
  },
  {
    step: 6,
    title: "Arquitectura Completa",
    description: "Sistema completo con todas las capas integradas",
    diagram: `graph TB
    subgraph "Frontend Layer"
        UI[User Interface]
        UX[User Experience]
    end
    
    subgraph "API Gateway"
        GW[Gateway]
        LB[Load Balancer]
    end
    
    subgraph "Services Layer"
        AUTH[Auth Service]
        USER[User Service]
        DATA[Data Service]
    end
    
    subgraph "Data Layer"
        PG[(PostgreSQL)]
        REDIS[(Redis Cache)]
        S3[(Object Storage)]
    end
    
    subgraph "Infrastructure"
        K8S[Kubernetes]
        MON[Monitoring]
        LOG[Logging]
    end
    
    subgraph "External"
        EXT[External APIs]
    end
    
    UI --> GW
    UX --> GW
    GW --> LB
    LB --> AUTH
    LB --> USER
    LB --> DATA
    AUTH --> PG
    USER --> PG
    DATA --> PG
    AUTH --> REDIS
    USER --> REDIS
    DATA --> S3
    DATA --> EXT
    
    K8S -.-> AUTH
    K8S -.-> USER
    K8S -.-> DATA
    MON -.-> AUTH
    MON -.-> USER
    MON -.-> DATA
    LOG -.-> AUTH
    LOG -.-> USER
    LOG -.-> DATA
    
    style UI fill:#3b82f6,stroke:#1e40af,color:#fff
    style UX fill:#3b82f6,stroke:#1e40af,color:#fff
    style GW fill:#10b981,stroke:#059669,color:#fff
    style LB fill:#10b981,stroke:#059669,color:#fff
    style AUTH fill:#f59e0b,stroke:#d97706,color:#fff
    style USER fill:#f59e0b,stroke:#d97706,color:#fff
    style DATA fill:#f59e0b,stroke:#d97706,color:#fff
    style PG fill:#8b5cf6,stroke:#7c3aed,color:#fff
    style REDIS fill:#ef4444,stroke:#dc2626,color:#fff
    style S3 fill:#06b6d4,stroke:#0891b2,color:#fff
    style K8S fill:#6b7280,stroke:#4b5563,color:#fff
    style MON fill:#6b7280,stroke:#4b5563,color:#fff
    style LOG fill:#6b7280,stroke:#4b5563,color:#fff
    style EXT fill:#ec4899,stroke:#db2777,color:#fff`
  }
];

interface ArchitectDummyProps {
  onComplete?: () => void;
}

export const ArchitectDummy = ({ onComplete }: ArchitectDummyProps) => {
  const [currentStep, setCurrentStep] = useState(0);
  const [isPlaying, setIsPlaying] = useState(true);
  const [isMermaidReady, setIsMermaidReady] = useState(false);
  const [isMermaidLoading, setIsMermaidLoading] = useState(false);
  const mermaidRef = useRef<HTMLDivElement>(null);

  // Total de pasos combinando análisis + diagrama
  const totalSteps = architectAnalysisSteps.length + architectureSteps.length;

  // Determinar fase actual basado solo en currentStep para evitar inconsistencias
  const isInAnalysisPhase = currentStep < architectAnalysisSteps.length;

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
            primaryColor: "#3b82f6",
            primaryTextColor: "#ffffff",
            primaryBorderColor: "#1e40af",
            lineColor: "#6b7280",
            secondaryColor: "#374151",
            tertiaryColor: "#1f2937",
            background: "transparent",
            mainBkg: "#1f2937",
            secondBkg: "#374151",
            tertiaryBkg: "#4b5563"
          },
          flowchart: {
            diagramPadding: 20,
            useMaxWidth: true,
            htmlLabels: true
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
        const diagramStep = currentStep - architectAnalysisSteps.length;
        const currentStepData = architectureSteps[diagramStep];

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
          const diagramStep = currentStep - architectAnalysisSteps.length;
          mermaidRef.current.innerHTML = `
            <div class="flex items-center justify-center h-64 text-muted-foreground">
              <div class="text-center">
                <p class="text-sm">Error renderizando diagrama</p>
                <p class="text-xs mt-1">${architectureSteps[diagramStep]?.title || 'Paso no encontrado'}</p>
              </div>
            </div>
          `;
        }
      }
    };

    renderDiagram();
  }, [currentStep, isMermaidReady, isInAnalysisPhase, architectAnalysisSteps.length]);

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
      return architectAnalysisSteps[currentStep];
    } else {
      const diagramStep = currentStep - architectAnalysisSteps.length;
      return architectureSteps[diagramStep];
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
                    <div className="w-32 h-32 border-4 border-blue-400/20 border-t-blue-400 rounded-full animate-spin mx-auto" />
                    <div className="absolute inset-0 flex items-center justify-center">
                      <div className="w-16 h-16 bg-blue-500/20 rounded-full flex items-center justify-center">
                        <div className="w-4 h-4 bg-blue-400 rounded-full animate-pulse" />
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
                    <h3 className="text-2xl font-semibold text-blue-400">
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
                    {architectAnalysisSteps.map((_, index) => (
                      <motion.div
                        key={index}
                        className={cn(
                          "w-3 h-3 rounded-full transition-all duration-300",
                          index === currentStep
                            ? "bg-blue-400 scale-125 shadow-lg shadow-blue-400/50"
                            : index < currentStep
                            ? "bg-blue-400/60"
                            : "bg-blue-400/20"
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
                className="relative bg-background/50 border border-blue-500/20 rounded-lg p-6 backdrop-blur-sm min-h-[500px] overflow-hidden"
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
                        <div className="animate-spin w-6 h-6 border-2 border-blue-400 border-t-transparent rounded-full mx-auto mb-2" />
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
                        <div className="animate-pulse w-6 h-6 border-2 border-blue-400/50 rounded-full mx-auto mb-2" />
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
                <h2 className="text-xl font-semibold bg-gradient-to-r from-foreground via-blue-500 to-foreground bg-clip-text text-transparent animate-[shimmer_4s_ease-in-out_infinite] bg-[length:200%_100%]">
                  Generando Diagrama de Arquitectura
                </h2>
              </motion.div>
            </motion.div>
          )}
        </AnimatePresence>
      </div>
    </motion.div>
  );
};
