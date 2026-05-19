"use client";

import { AgentType, AgentMessage } from '@/types/agent-types';

/**
 * Mock Orchestrator Service
 * 
 * Servicio centralizado para simular las respuestas de los agentes en modo demo.
 * Separa la lógica de simulación del hook de SSE para mejor mantenibilidad.
 * 
 * @example
 * ```typescript
 * const mockOrchestrator = new MockOrchestratorService();
 * const response = mockOrchestrator.getResponse('pm', 'Hola');
 * ```
 */

// ============================================
// SCRIPTS DE CONVERSACIÓN MOCK
// ============================================

/**
 * Script de conversación para el agente PMO
 * Simula un flujo de preguntas para entender el proyecto
 */
const PMO_SCRIPT: string[] = [
  '¡Hola! Soy tu asistente PMO. ¿Qué proyecto tenemos hoy?',
  'Me parece interesante. Para acercarme más a lo que buscas, te haré unas preguntas que me permitirán conocer mejor el proyecto.',
  '¿Para qué público estará destinada la calculadora? (estudiantes, profesionales, uso personal...)',
  'Perfecto, eso me ayuda mucho.\n\n¿Qué funcionalidades principales esperas? (operaciones básicas, científicas, historial...)',
  'Listo, me queda claro el alcance. Voy a tomar nota y preparar el resumen.'
];

/**
 * Scripts para el agente Architect
 * Incluye respuestas y preguntas automáticas
 */
const ARCHITECT_SCRIPTS = {
  responses: [
    'Perfecto, web es un buen inicio.',
    'Genial, me queda claro. Procederé a trabajar en la arquitectura esperada.'
  ],
  autoMessages: [
    'Antes de trabajar en la arquitectura, quiero confirmar algunos detalles.',
    '¿En qué plataforma debería funcionar la calculadora? (web, móvil, escritorio...)'
  ],
  secondQuestion: '¿Quieres que sea una aplicación independiente o parte de un sistema más grande?'
} as const;

// ============================================
// INTERFACES
// ============================================

/**
 * Respuesta del servicio mock
 */
export interface MockResponse {
  /** Mensaje de respuesta del agente */
  message: string;
  /** Si debe mostrar el componente dummy/visual */
  showDummy: boolean;
  /** Si el flujo del agente está completo */
  isComplete: boolean;
  /** Mensajes adicionales que enviar (para auto-mensajes) */
  additionalMessages?: MockMessage[];
}

/**
 * Mensaje adicional en la respuesta mock
 */
export interface MockMessage {
  /** Contenido del mensaje */
  content: string;
  /** Delay en ms antes de mostrar este mensaje */
  delay: number;
}

/**
 * Estado interno del servicio mock
 */
interface MockState {
  /** Índice actual en el script de PMO */
  pmoIndex: number;
  /** Índice de pregunta del Architect */
  architectQuestionIndex: number;
  /** Si PMO completó su flujo */
  pmoCompleted: boolean;
  /** Si Architect completó su flujo */
  architectCompleted: boolean;
}

// ============================================
// SERVICIO MOCK
// ============================================

/**
 * Servicio para simular respuestas de los agentes
 * 
 * Maneja el estado y la lógica de conversación simulada
 * para cada agente en modo demo/mock.
 */
export class MockOrchestratorService {
  private state: MockState;

  constructor() {
    this.state = {
      pmoIndex: 0,
      architectQuestionIndex: 0,
      pmoCompleted: false,
      architectCompleted: false,
    };
  }

  /**
   * Obtiene la respuesta mock para un agente
   * 
   * @param agent - Tipo de agente (pm, architect, developer)
   * @param userMessage - Mensaje del usuario (opcional, no se usa actualmente)
   * @returns Respuesta mock con mensaje, estado y acciones
   * 
   * @example
   * ```typescript
   * const response = mockOrchestrator.getResponse('pm', 'Hola');
   * console.log(response.message); // "¡Hola! Soy tu asistente PMO..."
   * console.log(response.showDummy); // false
   * console.log(response.isComplete); // false
   * ```
   */
  getResponse(agent: AgentType, userMessage?: string): MockResponse {
    switch (agent) {
      case 'pm':
        return this.getPMOResponse();
      case 'architect':
        return this.getArchitectResponse();
      case 'developer':
        return this.getDeveloperResponse();
      default:
        return {
          message: '',
          showDummy: false,
          isComplete: false,
        };
    }
  }

  /**
   * Genera respuesta del agente PMO
   * 
   * Maneja un flujo secuencial de 5 mensajes, donde el último
   * activa la visualización del dummy.
   */
  private getPMOResponse(): MockResponse {
    // Si ya completó, no responder más
    if (this.state.pmoCompleted) {
      return {
        message: '',
        showDummy: true,
        isComplete: true,
      };
    }

    const currentIndex = this.state.pmoIndex;
    const message = PMO_SCRIPT[currentIndex] ?? PMO_SCRIPT[PMO_SCRIPT.length - 1];
    
    // Avanzar índice (máximo hasta el último mensaje)
    this.state.pmoIndex = Math.min(currentIndex + 1, PMO_SCRIPT.length - 1);

    // Último mensaje (índice 4) activa el dummy
    const showDummy = currentIndex === 4;
    const isComplete = currentIndex >= 4;

    if (isComplete) {
      this.state.pmoCompleted = true;
    }

    return {
      message,
      showDummy,
      isComplete,
    };
  }

  /**
   * Genera respuesta del agente Architect
   * 
   * Maneja un flujo con auto-mensajes y preguntas de seguimiento.
   * - Primera respuesta: confirma la plataforma y hace segunda pregunta
   * - Segunda respuesta: confirma y activa el dummy
   */
  private getArchitectResponse(): MockResponse {
    // Si ya completó, no responder más
    if (this.state.architectCompleted) {
      return {
        message: '',
        showDummy: true,
        isComplete: true,
      };
    }

    const currentQuestionIndex = this.state.architectQuestionIndex;
    let message: string;
    let additionalMessages: MockMessage[] = [];
    let showDummy = false;
    let isComplete = false;

    if (currentQuestionIndex === 0) {
      // Primera respuesta + pregunta de seguimiento
      message = ARCHITECT_SCRIPTS.responses[0];
      additionalMessages = [
        {
          content: ARCHITECT_SCRIPTS.secondQuestion,
          delay: 1000,
        },
      ];
      this.state.architectQuestionIndex = 1;
    } else if (currentQuestionIndex === 1) {
      // Segunda respuesta + activar dummy
      message = ARCHITECT_SCRIPTS.responses[1];
      showDummy = true;
      isComplete = true;
      this.state.architectCompleted = true;
      this.state.architectQuestionIndex = 2;
    } else {
      // Ya completó
      message = '';
      showDummy = true;
      isComplete = true;
    }

    return {
      message,
      showDummy,
      isComplete,
      additionalMessages,
    };
  }

  /**
   * Genera respuesta del agente Developer
   * 
   * Por ahora no tiene flujo mock específico.
   * Se puede extender en el futuro si se necesita.
   */
  private getDeveloperResponse(): MockResponse {
    return {
      message: 'Analizando requerimientos y preparando implementación...',
      showDummy: false,
      isComplete: false,
    };
  }

  /**
   * Reinicia el estado de un agente específico o todos
   * 
   * @param agent - Agente a reiniciar, o undefined para todos
   * 
   * @example
   * ```typescript
   * // Reiniciar solo PMO
   * mockOrchestrator.reset('pm');
   * 
   * // Reiniciar todos los agentes
   * mockOrchestrator.reset();
   * ```
   */
  reset(agent?: AgentType): void {
    if (!agent) {
      // Reiniciar todos
      this.state = {
        pmoIndex: 0,
        architectQuestionIndex: 0,
        pmoCompleted: false,
        architectCompleted: false,
      };
      return;
    }

    // Reiniciar agente específico
    switch (agent) {
      case 'pm':
        this.state.pmoIndex = 0;
        this.state.pmoCompleted = false;
        break;
      case 'architect':
        this.state.architectQuestionIndex = 0;
        this.state.architectCompleted = false;
        break;
      case 'developer':
        // Developer no tiene estado por ahora
        break;
    }
  }

  /**
   * Obtiene el estado actual de un agente
   * 
   * @param agent - Tipo de agente
   * @returns Estado del agente
   */
  getAgentState(agent: AgentType): { isComplete: boolean; showDummy: boolean } {
    switch (agent) {
      case 'pm':
        return {
          isComplete: this.state.pmoCompleted,
          showDummy: this.state.pmoCompleted,
        };
      case 'architect':
        return {
          isComplete: this.state.architectCompleted,
          showDummy: this.state.architectCompleted,
        };
      case 'developer':
        return {
          isComplete: false,
          showDummy: false,
        };
      default:
        return {
          isComplete: false,
          showDummy: false,
        };
    }
  }

  /**
   * Verifica si debe mostrar el dummy para un agente
   * 
   * @param agent - Tipo de agente
   * @returns true si debe mostrar el dummy
   */
  shouldShowDummy(agent: AgentType): boolean {
    return this.getAgentState(agent).showDummy;
  }

  /**
   * Verifica si un agente completó su flujo
   * 
   * @param agent - Tipo de agente
   * @returns true si el agente completó su flujo
   */
  isAgentComplete(agent: AgentType): boolean {
    return this.getAgentState(agent).isComplete;
  }
}

// ============================================
// INSTANCIA SINGLETON
// ============================================

/**
 * Instancia única del servicio mock
 * 
 * Usar esta instancia en toda la aplicación para mantener
 * el estado consistente de las conversaciones mock.
 * 
 * @example
 * ```typescript
 * import { mockOrchestrator } from '@/services/mock-orchestrator';
 * 
 * const response = mockOrchestrator.getResponse('pm', 'Hola');
 * ```
 */
export const mockOrchestrator = new MockOrchestratorService();
