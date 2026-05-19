import { NextRequest } from 'next/server';

// Global map to track active streams and trigger events
const globalThis = global as typeof global & {
  pmoStreams?: Map<string, (events: { event: string; message: string; }[]) => void>;
};

if (!globalThis.pmoStreams) {
  globalThis.pmoStreams = new Map();
}

export function triggerPMOEvents(projectId: string, userMessage: string) {
  const streamHandler = globalThis.pmoStreams?.get(projectId);
  if (streamHandler) {
    streamHandler(MOCK_PMO_EVENTS);
  }
}

interface SSEPayload {
  agent: 'pm';
  event: string;
  project_id?: string;
  data: Record<string, unknown>;
}

const MOCK_PMO_EVENTS = [
  { event: 'pm.status', message: 'Actualizando estado del proyecto y cronograma...' },
  { event: 'pm.message', message: 'El proyecto avanza según lo planificado. Sprint actual al 75% de completitud.' },
  { event: 'pm.typing', message: 'Preparando reporte de progreso y métricas de desempeño...' },
  { event: 'pm.status', message: 'Análisis de riesgos completado. No se identificaron bloqueadores críticos.' },
  { event: 'pm.message', message: 'Recursos asignados optimamente. El equipo de desarrollo está trabajando eficientemente en las tareas priorizadas.' }
];

export async function GET(request: NextRequest) {
  const url = request.nextUrl;
  const projectId = url.searchParams.get('project_id') || 'default';

  console.log('📋 PMO SSE endpoint hit:', { projectId, fullUrl: request.url });

  const encoder = new TextEncoder();
  const stream = new ReadableStream({
    async start(controller) {
      try {
        // Send initial connection event
        const connectionPayload: SSEPayload = {
          agent: 'pm',
          event: 'pm.connected',
          project_id: projectId,
          data: {
            id: Date.now().toString(),
            message: 'Conectado al PMO - Gestión de Proyectos',
            content: 'Conectado al PMO - Gestión de Proyectos',
            timestamp: new Date().toISOString(),
            project_id: projectId
          }
        };

        controller.enqueue(encoder.encode(`data: ${JSON.stringify(connectionPayload)}\n\n`));

        // Register stream handler to wait for trigger
        const eventHandler = async (events: { event: string; message: string; }[]) => {
          console.log('📋 Starting PMO event sequence...');

          // Send mock events with realistic delays
          for (let i = 0; i < events.length; i++) {
            // Wait between 2.5-4 seconds for each event
            await new Promise(resolve => setTimeout(resolve, 2500 + Math.random() * 1500));

            // Check if client is still connected before sending
            if (request.signal.aborted) {
              console.log('🔌 Client disconnected during PMO sequence');
              break;
            }

            const eventPayload: SSEPayload = {
              agent: 'pm',
              event: events[i].event,
              project_id: projectId,
              data: {
                id: (Date.now() + i).toString(),
                message: events[i].message,
                content: events[i].message,
                timestamp: new Date().toISOString(),
                progress: Math.round(((i + 1) / events.length) * 100),
                project_id: projectId,
                step: i + 1,
                totalSteps: events.length,
                // Add some PMO-specific metadata
                projectMetrics: {
                  sprintProgress: Math.floor(Math.random() * 30) + 70, // 70-100%
                  teamVelocity: Math.floor(Math.random() * 20) + 80, // 80-100
                  riskLevel: Math.random() > 0.8 ? 'medium' : 'low',
                  blockers: Math.floor(Math.random() * 3) // 0-2 blockers
                }
              }
            };

            console.log(`📋 Sending PMO event:`, events[i].event);
            controller.enqueue(encoder.encode(`data: ${JSON.stringify(eventPayload)}\n\n`));
          }
        };

        // Register the handler
        globalThis.pmoStreams?.set(projectId, eventHandler);

        // Keep connection alive with heartbeat
        const heartbeat = setInterval(() => {
          if (request.signal.aborted) {
            clearInterval(heartbeat);
            return;
          }

          const heartbeatPayload: SSEPayload = {
            agent: 'pm',
            event: 'pm.heartbeat',
            project_id: projectId || 'default',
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
          globalThis.pmoStreams?.delete(projectId);
          controller.close();
        });

      } catch (error) {
        console.error('❌ Error in PMO SSE stream:', error);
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