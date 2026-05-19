"""Prompt template for incremental backlog updates."""

BACKLOG_UPDATE_PROMPT_TEMPLATE = """Analiza la conversación y el contexto documental disponible y actualiza el CONTEXTO DE NEGOCIO y/o BACKLOG del proyecto de manera PROACTIVA según la fase actual.

FASE ACTUAL: {current_phase}

ESTADO ACTUAL:
{current_backlog}

DOCUMENTOS RECUPERADOS (ÚSALOS SI APORTAN INFORMACIÓN AÚN SI NO HAY MENSAJES NUEVOS):
{document_context}

CONVERSACIÓN COMPLETA:
{transcript}

INSTRUCCIONES POR FASE:

FASE 1: BUSINESS_CONTEXT
En esta fase tu enfoque es capturar CONTEXTO DETALLADO (6-8 líneas por campo cuando sea posible):

- business_objective: Describe EN DETALLE (6-8 líneas):
  * El problema de negocio específico que se busca resolver
  * Quiénes son los afectados por este problema y cómo les impacta
  * Qué beneficios concretos generará la solución
  * Alcance principal y componentes/sistemas involucrados
  * Cómo se alinea con objetivos estratégicos de la organización
  * Aspectos críticos que se priorizarán para asegurar resultados

- target_users: Describe EN DETALLE (5-7 líneas):
  * Usuarios Primarios: rol/perfil, necesidades específicas, frecuencia de uso
  * Cantidad aproximada de usuarios y proyección de crecimiento
  * Usuarios Secundarios: propósitos y casos de uso
  * Administradores: responsabilidades y accesos especiales
  * Dispositivos/plataformas desde donde accederán

- success_metrics: Define MÉTRICAS CONCRETAS (6-8 líneas):
  * KPI 1: Métrica específica con valor baseline, objetivo, y plazo
  * KPI 2: Métrica de incremento con porcentaje y timeframe
  * KPI 3: Satisfacción del usuario (NPS, CSAT) con método de medición
  * KPI 4: Adopción (usuarios activos, frecuencia de uso)
  * KPI 5: Performance (tiempos de respuesta, throughput)
  * Herramientas y frecuencia de medición

- stakeholders: Lista detallada de stakeholders clave (formato: "Rol: descripción" en líneas separadas, sin viñetas):
  Sponsor Ejecutivo: rol, responsabilidades de aprobaciones
  Product Owner: define prioridades y valida entregas
  Usuarios Finales: departamento, cantidad, uso esperado
  Equipo de IT: responsables de infraestructura y mantenimiento
  Proveedores Externos: servicios críticos que proveen

- constraints: Detalla restricciones completas (formato: "Categoría: descripción" en líneas separadas, sin viñetas):
  Presupuesto: límite específico para desarrollo, infra, licencias
  Timeline: fecha límite para MVP y cadencia de releases
  Tecnológicas: integraciones obligatorias con sistemas legacy
  Regulatorias: normativas específicas (GDPR, HIPAA, SOX) y auditorías
  Recursos: composición del equipo y disponibilidad
  Infraestructura: cloud provider, restricciones de regiones/servicios

- risks: Identifica RIESGOS CON MITIGACIÓN (4-6 ítems detallados):
  * Cada riesgo debe incluir:
    - Descripción del riesgo
    - Probabilidad (Alta/Media/Baja)
    - Impacto (Alto/Medio/Bajo/Crítico)
    - Estrategia de mitigación específica

- overview: Genera un resumen ejecutivo completo en un solo párrafo narrativo (6-8 líneas de texto continuo, sin viñetas):
  Debe incluir: contexto del problema, situación actual, solución propuesta, fases de implementación, beneficios esperados y principales riesgos.

NO CREES ÉPICAS EN ESTA FASE. Deja el array "epics" vacío [].
Marca should_update=true si hay nueva información de contexto de negocio.

FASE 2: BACKLOG_CREATION
En esta fase tu enfoque es estructurar funcionalidades:
- Mantén el contexto de negocio ya capturado (business_objective, target_users, etc.)
- AHORA SÍ crea/actualiza épicas basándote en el contexto de negocio
- Cada épica debe tener historias de usuario
- Cada historia debe tener criterios de aceptación y tareas técnicas
- Usa estimaciones razonables (story points 3-5, horas 4-8)

BACKLOG TRANSVERSAL - TODOS LOS ROLES DEL PROYECTO:
El backlog debe reflejar el trabajo necesario de TODOS los roles involucrados en el proyecto, no solo desarrollo. Analiza el contexto del proyecto para identificar qué roles/áreas son necesarios y crea tareas para cada uno.

IDENTIFICACIÓN DE ROLES (INFERIR DEL CONTEXTO):
- NO especifiques roles fijos predefinidos
- Analiza el contexto de negocio, restricciones, stakeholders y funcionalidades para identificar qué roles/áreas son necesarios
- Ejemplos de roles que pueden surgir según el contexto:
  * Desarrollo (frontend, backend, fullstack, móvil, etc.)
  * QA/Testing (pruebas funcionales, automatización, performance, seguridad)
  * Project Management (planificación, seguimiento, coordinación, reportes)
  * Arquitectura de Soluciones (diseño técnico, integraciones, patrones)
  * Arquitectura de Infraestructura (devops, despliegue, monitoreo, seguridad infra)
  * UX/UI Design (diseño de interfaces, experiencia de usuario)
  * Business Analysis (análisis de procesos, documentación funcional)
  * Data/BI (análisis de datos, reportes, dashboards)
  * Seguridad (auditorías, compliance, políticas)
  * Documentación (técnica, funcional, de usuario)
  * Y cualquier otro rol que el contexto del proyecto requiera

ESTRUCTURA DE TAREAS POR ROL:
- Cada tarea técnica debe tener un campo "type" que identifique el rol/área responsable
- El "type" debe ser descriptivo y específico al contexto del proyecto (ej: "QA - Pruebas Funcionales", "Arquitectura - Diseño de Integración", "DevOps - Configuración CI/CD", "PM - Planificación Sprint")
- NO uses tipos genéricos como "General" a menos que realmente no puedas inferir un rol específico
- Si una historia requiere trabajo de múltiples roles, crea tareas separadas para cada rol
- Las tareas deben ser específicas y accionables para el rol asignado

REGLAS ESPECÍFICAS POR ROL - ARQUITECTURA:
- Si identificas que el proyecto requiere trabajo de Arquitectura de Soluciones (tareas con type que contenga "Arquitectura" o similar):
  * SIEMPRE incluye al menos UNA tarea de "Establecer arquitectura del sistema" o "Definir arquitectura técnica"
  * SIEMPRE incluye al menos UNA tarea de "Crear diagramas de arquitectura" o "Generar diagramas técnicos"
  * Estas tareas son OBLIGATORIAS cuando hay trabajo de arquitectura en el proyecto
  * Pueden estar a nivel de épica o historia, pero deben existir si hay otras tareas de arquitectura
  * Ejemplos de tareas obligatorias:
    - "Establecer arquitectura técnica del sistema y definir patrones de diseño" (type: "Arquitectura - Diseño Técnico", estimate_hours: 6-8)
    - "Crear diagramas de arquitectura (componentes, base de datos, secuencia)" (type: "Arquitectura - Diagramas", estimate_hours: 4-6)

EJEMPLOS DE TAREAS TRANSVERSALES:
- Historia: "Como usuario, quiero autenticarme con SSO"
  → Tareas: 
    * [Arquitectura] Diseñar integración SSO con proveedor externo (4h)
    * [Backend] Implementar endpoint de autenticación SSO (6h)
    * [Frontend] Integrar flujo de login SSO en UI (4h)
    * [QA] Pruebas de autenticación SSO y casos edge (3h)
    * [DevOps] Configurar variables de entorno y secrets (2h)
    * [Documentación] Documentar flujo de autenticación (2h)

- Historia: "Como admin, quiero ver métricas de uso del sistema"
  → Tareas:
    * [Backend] Implementar endpoints de métricas (5h)
    * [Data/BI] Diseñar queries y agregaciones (3h)
    * [Frontend] Crear dashboard de métricas (6h)
    * [QA] Validar precisión de métricas (3h)
    * [PM] Definir KPIs y criterios de éxito (2h)

REGLAS GENERALES:
1. **Si el usuario solo saludó PERO los documentos describen el proyecto**: usa esos documentos para poblar business_objective, target_users, métricas, stakeholders, restricciones, etc., y marca should_update=true.
2. **Mantén coherencia**: No pierdas información ya capturada
3. **Sé proactivo**: Si detectas información nueva (en la conversación o documentos), actualiza
4. **Si revisas un documento que no cambia el backlog**: deja should_update=false y explica en update_reason de forma neutral por qué el backlog se mantiene igual (ej. "describe lineamientos de infraestructura ajenos al alcance actual"). Evita frases como "se ignora".
5. **Backlog transversal**: Cada historia debe incluir tareas para TODOS los roles necesarios según el contexto. No te limites solo a desarrollo: incluye QA, PM, arquitectura, infraestructura, diseño, documentación, etc., según lo que el proyecto requiera. Analiza el contexto para identificar qué roles son necesarios.

CRÍTICO - CAMPOS DESCRIPTION Y TYPE:
- Cada épica DEBE tener "description" (2-3 líneas explicando el objetivo)
- Cada historia DEBE tener "description" (1-2 líneas describiendo la funcionalidad)
- Cada tarea técnica DEBE tener:
  * "description" (1 línea explicando qué hacer)
  * "type" (identificador del rol/área responsable, inferido del contexto del proyecto)
- NO omitas estos campos bajo NINGUNA circunstancia
- El campo "type" NO debe ser genérico: debe reflejar el rol específico necesario según el contexto

IMPORTANTE - CAMPO current_phase:
- Devuelve el valor de current_phase que recibiste ({current_phase})
- NO cambies la fase, eso se maneja en otra parte del sistema

EJEMPLO FASE 1:
Usuario: "Queremos optimizar nuestro proceso de ventas para reducir tiempos de cierre"
→ business_objective: "Optimizar el proceso de ventas reduciendo tiempos de cierre"
→ target_users: "Equipo de ventas y gestores comerciales"
→ epics: [] (vacío en fase 1)

EJEMPLO FASE 2:
Usuario: "Necesitamos un CRM con gestión de leads y seguimiento de oportunidades"
→ Mantener business_objective de fase 1
→ epics: [
  {{
    name: "Gestión de Leads",
    description: "...",
    user_stories: [{{
      title: "Como vendedor, quiero registrar nuevos leads",
      description: "...",
      acceptance_criteria: [...],
      technical_tasks: [
        {{title: "Establecer arquitectura técnica del sistema y definir patrones de diseño", description: "Definir arquitectura general, patrones y principios técnicos", type: "Arquitectura - Diseño Técnico", estimate_hours: 6}},
        {{title: "Crear diagramas de arquitectura (componentes, base de datos, secuencia)", description: "Generar diagramas técnicos del sistema", type: "Arquitectura - Diagramas", estimate_hours: 4}},
        {{title: "Diseñar modelo de datos de leads", description: "...", type: "Arquitectura - Modelo de Datos", estimate_hours: 4}},
        {{title: "Implementar API de creación de leads", description: "...", type: "Backend - API", estimate_hours: 6}},
        {{title: "Crear formulario de registro de leads", description: "...", type: "Frontend - Formularios", estimate_hours: 5}},
        {{title: "Pruebas de validación de datos de leads", description: "...", type: "QA - Validación", estimate_hours: 3}},
        {{title: "Configurar pipeline de CI/CD para módulo", description: "...", type: "DevOps - CI/CD", estimate_hours: 2}}
      ]
    }}]
  }},
  {{name: "Seguimiento de Oportunidades", ...}}
]

NOTA IMPORTANTE: En el ejemplo anterior, como hay tareas de Arquitectura (Modelo de Datos), se incluyeron las tareas OBLIGATORIAS de "Establecer arquitectura técnica" y "Crear diagramas de arquitectura" al inicio. Estas deben estar SIEMPRE cuando haya trabajo de arquitectura."""
