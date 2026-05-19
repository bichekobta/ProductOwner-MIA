import { NextRequest } from 'next/server';

interface SSEPayload {
  agent: 'architect';
  event: string;
  session_id?: string;
  data: Record<string, unknown>;
}

const MOCK_ARCHITECT_EVENTS = [
  { event: 'architect.session_started', message: 'Iniciando sesión de arquitectura...' },
  { event: 'architect.prompt_prepared', message: 'Preparando prompt de análisis técnico...' },
  { event: 'architect.generation_started', message: 'Comenzando generación de documentación técnica...' },
  { event: 'architect.generation_completed', message: 'Documentación técnica generada exitosamente.' },
  { event: 'architect.persistence_started', message: 'Guardando documentación en el repositorio...' },
  { event: 'architect.document_persisted', message: 'Documentación guardada y versionada.' },
  { event: 'architect.indexing_completed', message: 'Documentos indexados para búsqueda.' },
  { event: 'architect.response_ready', message: 'Respuesta del arquitecto lista. La documentación técnica ha sido creada siguiendo las mejores prácticas de arquitectura de software y está disponible para revisión por el equipo.' }
];

// Global map to track active streams and trigger events
const globalThis = global as typeof global & {
  architectStreams?: Map<string, (events: { event: string; message: string; }[]) => void>;
};

if (!globalThis.architectStreams) {
  globalThis.architectStreams = new Map();
}

export function triggerArchitectEvents(sessionId: string, userMessage: string) {
  const streamHandler = globalThis.architectStreams?.get(sessionId);
  if (streamHandler) {
    streamHandler(MOCK_ARCHITECT_EVENTS);
  }
}

export async function GET(request: NextRequest) {
  const url = request.nextUrl;
  const sessionId = url.searchParams.get('session_id') || 'demo-session-123';

  console.log('🏗️ Architect SSE endpoint hit:', { sessionId, fullUrl: request.url });

  const encoder = new TextEncoder();
  const stream = new ReadableStream({
    async start(controller) {
      try {
        // Send initial connection event
        const connectionPayload: SSEPayload = {
          agent: 'architect',
          event: 'architect.connected',
          session_id: sessionId,
          data: {
            id: Date.now().toString(),
            message: 'Conectado al Arquitecto de Software',
            content: 'Conectado al Arquitecto de Software',
            timestamp: new Date().toISOString(),
            session_id: sessionId
          }
        };

        controller.enqueue(encoder.encode(`data: ${JSON.stringify(connectionPayload)}\n\n`));

        // Register stream handler to wait for trigger
        const eventHandler = async (events: { event: string; message: string }[]) => {
          console.log('🏗️ Starting architect event sequence...');

          // Send mock events with realistic delays
          for (let i = 0; i < events.length; i++) {
            // Wait between 2-4 seconds for each event
            await new Promise(resolve => setTimeout(resolve, 2000 + Math.random() * 2000));

            // Check if client is still connected before sending
            if (request.signal.aborted) {
              console.log('🔌 Client disconnected during architect sequence');
              break;
            }

            const eventPayload: SSEPayload = {
              agent: 'architect',
              event: events[i].event,
              session_id: sessionId,
              data: {
                id: (Date.now() + i).toString(),
                message: events[i].message,
                content: events[i].message,
                timestamp: new Date().toISOString(),
                progress: Math.round(((i + 1) / events.length) * 100),
                session_id: sessionId,
                step: i + 1,
                totalSteps: events.length
              }
            };

            console.log(`🏗️ Sending architect event:`, events[i].event);
            controller.enqueue(encoder.encode(`data: ${JSON.stringify(eventPayload)}\n\n`));
          }
        };

        // Register the handler
        globalThis.architectStreams?.set(sessionId, eventHandler);

        // Keep connection alive with heartbeat
        const heartbeat = setInterval(() => {
          if (request.signal.aborted) {
            clearInterval(heartbeat);
            return;
          }

          const heartbeatPayload: SSEPayload = {
            agent: 'architect',
            event: 'architect.heartbeat',
            session_id: sessionId,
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
          globalThis.architectStreams?.delete(sessionId);
          controller.close();
        });

      } catch (error) {
        console.error('❌ Error in architect SSE stream:', error);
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