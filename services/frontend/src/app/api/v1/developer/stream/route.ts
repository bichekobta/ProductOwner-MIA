import { NextRequest } from 'next/server';

// Global map to track active streams and trigger events
const globalThis = global as typeof global & {
  developerStreams?: Map<string, (events: { event: string; message: string; }[]) => void>;
};

if (!globalThis.developerStreams) {
  globalThis.developerStreams = new Map();
}

export function triggerDeveloperEvents(threadId: string, userMessage: string) {
  const streamHandler = globalThis.developerStreams?.get(threadId);
  if (streamHandler) {
    streamHandler(MOCK_DEVELOPER_EVENTS);
  }
}

interface SSEPayload {
  agent: 'developer';
  event: string;
  thread_id?: string;
  data: Record<string, unknown>;
}

const MOCK_DEVELOPER_EVENTS = [
  { event: 'developer.spec_built', message: 'Especificaciones técnicas construidas basadas en la arquitectura...' },
  { event: 'developer.plan_created', message: 'Plan de desarrollo creado con tareas priorizadas...' },
  { event: 'developer.retrieval_started', message: 'Iniciando recuperación y análisis del código base...' },
  { event: 'developer.retrieval_completed', message: 'Código base analizado. Identificados patrones y dependencias.' },
  { event: 'developer.coder_started', message: 'Iniciando proceso de codificación automática...' },
  { event: 'developer.coder_command', message: 'Ejecutando comandos de desarrollo y generación de código...' },
  { event: 'developer.coder_completed', message: 'Codificación completada. Archivos generados y actualizados.' },
  { event: 'developer.tests_completed', message: 'Pruebas unitarias e integración ejecutadas exitosamente.' },
  { event: 'developer.vcs_completed', message: 'Cambios confirmados en el sistema de control de versiones. Pull request creado para revisión.' }
];

export async function GET(request: NextRequest) {
  const url = request.nextUrl;
  const threadId = url.searchParams.get('thread_id') || 'demo-thread-456';

  console.log('👨‍💻 Developer SSE endpoint hit:', { threadId, fullUrl: request.url });

  const encoder = new TextEncoder();
  const stream = new ReadableStream({
    async start(controller) {
      try {
        // Send initial connection event
        const connectionPayload: SSEPayload = {
          agent: 'developer',
          event: 'developer.connected',
          thread_id: threadId,
          data: {
            id: Date.now().toString(),
            message: 'Conectado al Desarrollador',
            content: 'Conectado al Desarrollador',
            timestamp: new Date().toISOString(),
            thread_id: threadId
          }
        };

        controller.enqueue(encoder.encode(`data: ${JSON.stringify(connectionPayload)}\n\n`));

        // Register stream handler to wait for trigger
        const eventHandler = async (events: { event: string; message: string; }[]) => {
          console.log('👨‍💻 Starting developer event sequence...');

          // Send mock events with realistic delays
          for (let i = 0; i < events.length; i++) {
            // Wait between 1.5-3.5 seconds for each event
            await new Promise(resolve => setTimeout(resolve, 1500 + Math.random() * 2000));

            // Check if client is still connected before sending
            if (request.signal.aborted) {
              console.log('🔌 Client disconnected during developer sequence');
              break;
            }

            const eventPayload: SSEPayload = {
              agent: 'developer',
              event: events[i].event,
              thread_id: threadId,
              data: {
                id: (Date.now() + i).toString(),
                message: events[i].message,
                content: events[i].message,
                timestamp: new Date().toISOString(),
                progress: Math.round(((i + 1) / events.length) * 100),
                thread_id: threadId,
                step: i + 1,
                totalSteps: events.length,
                // Add some developer-specific metadata
                ...(events[i].event.includes('coder') && {
                  filesModified: Math.floor(Math.random() * 5) + 1,
                  linesOfCode: Math.floor(Math.random() * 200) + 50
                })
              }
            };

            console.log(`👨‍💻 Sending developer event:`, events[i].event);
            controller.enqueue(encoder.encode(`data: ${JSON.stringify(eventPayload)}\n\n`));
          }
        };

        // Register the handler
        globalThis.developerStreams?.set(threadId, eventHandler);

        // Keep connection alive with heartbeat
        const heartbeat = setInterval(() => {
          if (request.signal.aborted) {
            clearInterval(heartbeat);
            return;
          }

          const heartbeatPayload: SSEPayload = {
            agent: 'developer',
            event: 'developer.heartbeat',
            thread_id: threadId || 'demo-thread-456',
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
          globalThis.developerStreams?.delete(threadId);
          controller.close();
        });

      } catch (error) {
        console.error('❌ Error in developer SSE stream:', error);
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