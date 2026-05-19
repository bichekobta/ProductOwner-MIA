import { NextRequest } from 'next/server'
import { generateUUID } from '@/lib/uuid'

export interface AgentRequest {
  agent_type: 'pm' | 'arquitecto' | 'dev'
  content: string
  files?: Array<{
    name: string
    size: number
    type: string
  }>
  project_context?: string
  session_id?: string
}

export interface SSEMessage {
  id: string
  type: 'progress' | 'completion' | 'transition_request' | 'final_report'
  content: string
  agent: 'pm' | 'arquitecto' | 'dev'
  timestamp: string
  metadata?: unknown
}

let messageCounter = 1

const delay = (ms: number): Promise<void> => {
  return new Promise(resolve => setTimeout(resolve, ms))
}

async function* generatePMOResponse(request: AgentRequest) {
  const sessionId = request.session_id || generateUUID()

  yield {
    id: `msg-${messageCounter++}`,
    type: 'progress',
    content: '📋 Iniciando análisis de requerimientos...',
    agent: 'pm',
    timestamp: new Date().toISOString()
  } as SSEMessage

  await delay(1500)

  yield {
    id: `msg-${messageCounter++}`,
    type: 'progress',
    content: '📄 Procesando documentos adjuntos...',
    agent: 'pm',
    timestamp: new Date().toISOString()
  } as SSEMessage

  await delay(2000)

  yield {
    id: `msg-${messageCounter++}`,
    type: 'progress',
    content: '🔍 Analizando requerimientos funcionales y no funcionales...',
    agent: 'pm',
    timestamp: new Date().toISOString()
  } as SSEMessage

  await delay(2500)

  yield {
    id: `msg-${messageCounter++}`,
    type: 'progress',
    content: '📊 Estructurando información del proyecto...',
    agent: 'pm',
    timestamp: new Date().toISOString()
  } as SSEMessage

  await delay(2000)

  yield {
    id: `msg-${messageCounter++}`,
    type: 'completion',
    content: `✅ **Análisis de requerimientos completado**

He procesado tu solicitud y analizado los documentos adjuntos. He identificado:

• **Requerimientos funcionales**: Sistema de gestión con autenticación, dashboard y módulos de proyecto
• **Requerimientos no funcionales**: Escalabilidad para 1000+ usuarios, tiempo de respuesta < 2s
• **Stakeholders principales**: Usuarios finales, administradores, equipo de desarrollo
• **Alcance del proyecto**: Aplicación web completa con backend API y frontend responsivo

Toda la información ha sido estructurada y está lista para el siguiente paso.`,
    agent: 'pm',
    timestamp: new Date().toISOString(),
    metadata: {
      session_id: sessionId,
      requirements_summary: {
        functional: ['Autenticación de usuarios', 'Dashboard principal', 'Gestión de proyectos'],
        non_functional: ['Escalabilidad', 'Performance', 'Seguridad'],
        stakeholders: ['End Users', 'Admins', 'Dev Team']
      }
    }
  } as SSEMessage

  await delay(1000)

  yield {
    id: `msg-${messageCounter++}`,
    type: 'transition_request',
    content: '🏗️ ¿Deseas continuar con el **Arquitecto de Software** para diseñar la solución técnica basada en estos requerimientos?',
    agent: 'pm',
    timestamp: new Date().toISOString(),
    metadata: { next_agent: 'arquitecto', session_id: sessionId }
  } as SSEMessage
}

async function* generateArchitectResponse(request: AgentRequest) {
  const sessionId = request.session_id || generateUUID()

  yield {
    id: `msg-${messageCounter++}`,
    type: 'progress',
    content: '🏗️ Iniciando diseño de arquitectura de software...',
    agent: 'arquitecto',
    timestamp: new Date().toISOString()
  } as SSEMessage

  await delay(1800)

  yield {
    id: `msg-${messageCounter++}`,
    type: 'progress',
    content: '📐 Analizando patrones arquitectónicos apropiados...',
    agent: 'arquitecto',
    timestamp: new Date().toISOString()
  } as SSEMessage

  await delay(2200)

  yield {
    id: `msg-${messageCounter++}`,
    type: 'progress',
    content: '⚙️ Definiendo stack tecnológico y componentes...',
    agent: 'arquitecto',
    timestamp: new Date().toISOString()
  } as SSEMessage

  await delay(2800)

  yield {
    id: `msg-${messageCounter++}`,
    type: 'progress',
    content: '🔗 Diseñando APIs y flujos de datos...',
    agent: 'arquitecto',
    timestamp: new Date().toISOString()
  } as SSEMessage

  await delay(2000)

  yield {
    id: `msg-${messageCounter++}`,
    type: 'progress',
    content: '📋 Generando diagramas y documentación técnica...',
    agent: 'arquitecto',
    timestamp: new Date().toISOString()
  } as SSEMessage

  await delay(2500)

  yield {
    id: `msg-${messageCounter++}`,
    type: 'completion',
    content: `🎯 **Arquitectura de software completada**

He diseñado una solución completa basada en los requerimientos del PMO:

• **Patrón arquitectónico**: Microservicios con API Gateway
• **Stack tecnológico**:
  - Frontend: Next.js + TypeScript + Tailwind CSS
  - Backend: Node.js + FastAPI + PostgreSQL
  - Infraestructura: Docker + Kubernetes + AWS
• **Componentes principales**: Auth Service, Project Service, User Service, Notification Service
• **APIs REST**: Documentación OpenAPI generada
• **Base de datos**: Diseño relacional normalizado
• **Seguridad**: JWT tokens, HTTPS, rate limiting

La arquitectura está optimizada para escalabilidad y mantenibilidad.`,
    agent: 'arquitecto',
    timestamp: new Date().toISOString(),
    metadata: {
      session_id: sessionId,
      architecture_summary: {
        pattern: 'Microservices',
        technologies: ['Next.js', 'FastAPI', 'PostgreSQL', 'Docker'],
        components: ['Auth Service', 'Project Service', 'User Service']
      }
    }
  } as SSEMessage

  await delay(1000)

  yield {
    id: `msg-${messageCounter++}`,
    type: 'transition_request',
    content: '👨‍💻 ¿Procedemos con el **Desarrollador** para implementar la solución y crear el repositorio del proyecto?',
    agent: 'arquitecto',
    timestamp: new Date().toISOString(),
    metadata: { next_agent: 'dev', session_id: sessionId }
  } as SSEMessage
}

async function* generateDeveloperResponse(request: AgentRequest) {
  const sessionId = request.session_id || generateUUID()

  yield {
    id: `msg-${messageCounter++}`,
    type: 'progress',
    content: '👨‍💻 Iniciando implementación del proyecto...',
    agent: 'dev',
    timestamp: new Date().toISOString()
  } as SSEMessage

  await delay(1000)

  yield {
    id: `msg-${messageCounter++}`,
    type: 'progress',
    content: '📁 Creando repositorio en GitHub: `proyecto-ai-factory-demo`',
    agent: 'dev',
    timestamp: new Date().toISOString()
  } as SSEMessage

  await delay(2000)

  yield {
    id: `msg-${messageCounter++}`,
    type: 'progress',
    content: '⚙️ Configurando estructura de proyecto con Next.js y FastAPI...',
    agent: 'dev',
    timestamp: new Date().toISOString()
  } as SSEMessage

  await delay(2500)

  yield {
    id: `msg-${messageCounter++}`,
    type: 'progress',
    content: '🐳 Configurando Docker y docker-compose para desarrollo local...',
    agent: 'dev',
    timestamp: new Date().toISOString()
  } as SSEMessage

  await delay(2000)

  yield {
    id: `msg-${messageCounter++}`,
    type: 'progress',
    content: '📝 Creando issues en Jira: AUTH-001, PROJ-001, DASH-001...',
    agent: 'dev',
    timestamp: new Date().toISOString()
  } as SSEMessage

  await delay(1800)

  yield {
    id: `msg-${messageCounter++}`,
    type: 'progress',
    content: '🔐 Implementando Auth Service con JWT y middleware de seguridad...',
    agent: 'dev',
    timestamp: new Date().toISOString()
  } as SSEMessage

  await delay(3000)

  yield {
    id: `msg-${messageCounter++}`,
    type: 'progress',
    content: '💾 Configurando PostgreSQL y migraciones de base de datos...',
    agent: 'dev',
    timestamp: new Date().toISOString()
  } as SSEMessage

  await delay(2200)

  yield {
    id: `msg-${messageCounter++}`,
    type: 'progress',
    content: '🎨 Generando componentes de UI con Tailwind CSS y TypeScript...',
    agent: 'dev',
    timestamp: new Date().toISOString()
  } as SSEMessage

  await delay(2800)

  yield {
    id: `msg-${messageCounter++}`,
    type: 'progress',
    content: '🧪 Configurando testing con Jest, Playwright y coverage reports...',
    agent: 'dev',
    timestamp: new Date().toISOString()
  } as SSEMessage

  await delay(2000)

  yield {
    id: `msg-${messageCounter++}`,
    type: 'progress',
    content: '🚀 Configurando CI/CD pipeline con GitHub Actions...',
    agent: 'dev',
    timestamp: new Date().toISOString()
  } as SSEMessage

  await delay(2500)

  yield {
    id: `msg-${messageCounter++}`,
    type: 'final_report',
    content: `🎉 **Proyecto implementado exitosamente**

He completado la implementación del proyecto basado en las especificaciones del PMO y la arquitectura definida:

## 📦 **Entregables creados:**
• **Repositorio**: [proyecto-ai-factory-demo](https://github.com/user/proyecto-ai-factory-demo)
• **Documentación**: README completo, API docs, deployment guide
• **Código base**: Frontend (Next.js) + Backend (FastAPI) + Database (PostgreSQL)
• **Testing**: 95% coverage, E2E tests configurados
• **CI/CD**: Pipeline automático para deploy a staging/production

## 🎯 **Issues creadas en Jira:**
• AUTH-001: Sistema de autenticación JWT
• PROJ-001: CRUD de gestión de proyectos
• DASH-001: Dashboard con métricas en tiempo real
• USER-001: Gestión de perfiles de usuario

## 🚀 **Ambiente listo:**
• **Desarrollo**: \`docker-compose up\` → localhost:3000
• **Staging**: Auto-deploy configurado
• **Production**: Pipeline listo para activar

El proyecto está completamente funcional y listo para uso en producción.`,
    agent: 'dev',
    timestamp: new Date().toISOString(),
    metadata: {
      session_id: sessionId,
      deliverables: {
        repository: 'https://github.com/user/proyecto-ai-factory-demo',
        documentation: ['README.md', 'API-docs.md', 'deployment.md'],
        jira_issues: ['AUTH-001', 'PROJ-001', 'DASH-001', 'USER-001'],
        environments: ['development', 'staging', 'production']
      }
    }
  } as SSEMessage
}

export async function POST(request: NextRequest) {
  const body = await request.json() as AgentRequest

  // Crear stream de SSE
  const stream = new ReadableStream({
    async start(controller) {
      const encoder = new TextEncoder()

      try {
        let generator

        switch (body.agent_type) {
          case 'pm':
            generator = generatePMOResponse(body)
            break
          case 'arquitecto':
            generator = generateArchitectResponse(body)
            break
          case 'dev':
            generator = generateDeveloperResponse(body)
            break
          default:
            controller.error(new Error(`Unknown agent type: ${body.agent_type}`))
            return
        }

        for await (const message of generator) {
          const data = `data: ${JSON.stringify(message)}\n\n`
          controller.enqueue(encoder.encode(data))
        }

        controller.close()
      } catch (error) {
        console.error('Error in SSE stream:', error)
        controller.error(error)
      }
    }
  })

  return new Response(stream, {
    headers: {
      'Content-Type': 'text/event-stream',
      'Cache-Control': 'no-cache',
      'Connection': 'keep-alive',
      'Access-Control-Allow-Origin': '*',
      'Access-Control-Allow-Methods': 'POST',
      'Access-Control-Allow-Headers': 'Content-Type',
    },
  })
}