import { NextRequest } from 'next/server';

interface SSEPayload {
  agent: 'architect' | 'developer' | 'pm';
  event: string;
  session_id?: string;
  thread_id?: string;
  data: Record<string, unknown>;
}

// Mock data for simulating agent responses
const MOCK_ARCHITECT_EVENTS = [
  { event: 'architect.session_started', message: 'Iniciando sesión de arquitectura...' },
  { event: 'architect.prompt_prepared', message: 'Preparando prompt de análisis...' },
  { event: 'architect.generation_started', message: 'Comenzando generación de documentación técnica...' },
  { event: 'architect.generation_completed', message: 'Documentación técnica generada exitosamente.' },
  { event: 'architect.persistence_started', message: 'Guardando documentación...' },
  { event: 'architect.document_persisted', message: 'Documentación guardada en el sistema.' },
  { event: 'architect.indexing_completed', message: 'Indexación completada.' },
  { event: 'architect.response_ready', message: 'Respuesta del arquitecto lista. La documentación técnica ha sido creada y está disponible para revisión.' }
];

const MOCK_DEVELOPER_EVENTS = [
  { event: 'developer.spec_built', message: 'Especificaciones técnicas construidas...' },
  { event: 'developer.plan_created', message: 'Plan de desarrollo creado...' },
  { event: 'developer.retrieval_started', message: 'Iniciando recuperación de código base...' },
  { event: 'developer.retrieval_completed', message: 'Código base analizado exitosamente.' },
  { event: 'developer.coder_started', message: 'Iniciando proceso de codificación...' },
  { event: 'developer.coder_command', message: 'Ejecutando comandos de desarrollo...' },
  { event: 'developer.coder_completed', message: 'Codificación completada.' },
  { event: 'developer.tests_completed', message: 'Pruebas ejecutadas exitosamente.' },
  { event: 'developer.vcs_completed', message: 'Cambios confirmados en el sistema de control de versiones.' }
];

const MOCK_PMO_EVENTS = [
  { event: 'pm.status', message: 'Actualizando estado del proyecto...' },
  { event: 'pm.message', message: 'El proyecto avanza según lo planificado. Se han completado las tareas críticas.' },
  { event: 'pm.typing', message: 'Preparando reporte de progreso...' }
];

function getAgentFromUrl(url: string): 'architect' | 'developer' | 'pm' | null {
  if (url.includes('/architect/stream')) return 'architect';
  if (url.includes('/developer/stream')) return 'developer';
  if (url.includes('/pm/stream')) return 'pm';
  return null;
}

function getMockEvents(agent: 'architect' | 'developer' | 'pm') {
  switch (agent) {
    case 'architect': return MOCK_ARCHITECT_EVENTS;
    case 'developer': return MOCK_DEVELOPER_EVENTS;
    case 'pm': return MOCK_PMO_EVENTS;
  }
}

export async function GET(request: NextRequest) {
  const url = request.nextUrl;
  const agent = getAgentFromUrl(url.pathname);

  if (!agent) {
    return new Response('Agent not found', { status: 404 });
  }

  const sessionId = url.searchParams.get('session_id');
  const threadId = url.searchParams.get('thread_id');
  const projectId = url.searchParams.get('project_id');

  console.log(`🎭 Mock SSE endpoint hit for ${agent}:`, {
    sessionId,
    threadId,
    projectId,
    fullUrl: request.url
  });

  const encoder = new TextEncoder();
  const stream = new ReadableStream({
    async start(controller) {
      const events = getMockEvents(agent);

      try {
        // Send initial connection event
        const connectionPayload: SSEPayload = {
          agent,
          event: `${agent}.connected`,
          session_id: sessionId || undefined,
          thread_id: threadId || undefined,
          data: {
            id: Date.now().toString(),
            message: `Conectado al agente ${agent}`,
            timestamp: new Date().toISOString(),
            ...(sessionId && { session_id: sessionId }),
            ...(threadId && { thread_id: threadId }),
            ...(projectId && { project_id: projectId })
          }
        };

        controller.enqueue(encoder.encode(`data: ${JSON.stringify(connectionPayload)}\n\n`));

        // Send mock events with delays
        for (let i = 0; i < events.length; i++) {
          await new Promise(resolve => setTimeout(resolve, 2000 + Math.random() * 1000));

          const eventPayload: SSEPayload = {
            agent,
            event: events[i].event,
            session_id: sessionId || undefined,
            thread_id: threadId || undefined,
            data: {
              id: (Date.now() + i).toString(),
              message: events[i].message,
              content: events[i].message,
              timestamp: new Date().toISOString(),
              progress: Math.round(((i + 1) / events.length) * 100),
              ...(sessionId && { session_id: sessionId }),
              ...(threadId && { thread_id: threadId }),
              ...(projectId && { project_id: projectId })
            }
          };

          console.log(`📡 Sending mock event for ${agent}:`, events[i].event);
          controller.enqueue(encoder.encode(`data: ${JSON.stringify(eventPayload)}\n\n`));

          // Check if client is still connected
          if (request.signal.aborted) {
            console.log(`🔌 Client disconnected from ${agent} stream`);
            break;
          }
        }

        // Keep connection alive with heartbeat
        const heartbeat = setInterval(() => {
          if (request.signal.aborted) {
            clearInterval(heartbeat);
            return;
          }

          const heartbeatPayload: SSEPayload = {
            agent,
            event: `${agent}.heartbeat`,
            session_id: sessionId || undefined,
            thread_id: threadId || undefined,
            data: {
              id: Date.now().toString(),
              timestamp: new Date().toISOString(),
              status: 'active'
            }
          };

          controller.enqueue(encoder.encode(`data: ${JSON.stringify(heartbeatPayload)}\n\n`));
        }, 30000); // Every 30 seconds

        // Clean up on disconnect
        request.signal.addEventListener('abort', () => {
          clearInterval(heartbeat);
          controller.close();
        });

      } catch (error) {
        console.error(`❌ Error in ${agent} SSE stream:`, error);
        controller.error(error);
      }
    }
  });

  return new Response(stream, {
    headers: {
      'Content-Type': 'text/event-stream',
      'Cache-Control': 'no-cache',
      'Connection': 'keep-alive',
      'Access-Control-Allow-Origin': '*',
      'Access-Control-Allow-Methods': 'GET',
      'Access-Control-Allow-Headers': 'Cache-Control',
    },
  });
}