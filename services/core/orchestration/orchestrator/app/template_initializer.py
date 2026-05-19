"""Global documentation template initialization."""

from __future__ import annotations

import logging
import os
from typing import Any, Dict

import httpx

logger = logging.getLogger(__name__)

STORAGE_SERVICE_URL = os.getenv("STORAGE_SERVICE_URL", "http://storage-service:8206")

TEMPLATE_DEFINITIONS: Dict[str, str] = {
    "Owner": """# Plantilla de Documento - Owner (profunda y explicativa)

## Contexto del Proyecto
- Nombre del proyecto, versión y sponsor ejecutivo:
- Stakeholders clave y roles (patrocinador, usuarios finales, áreas impactadas):
- Visión resumida (qué se busca cambiar/mejorar y por qué ahora):
- Dolor actual y motivaciones del negocio (incluye datos, quejas, costos, SLAs rotos):
- Situación actual del ecosistema (procesos, herramientas, tecnologías, contratos vigentes):

## Objetivos de Negocio
- Objetivo estratégico 1 (impacto esperado, métrica de éxito, línea base y meta temporal):
- Objetivo estratégico 2 (cómo se conecta con OKRs/planes corporativos):
- Objetivo estratégico 3 (indicador financiero, experiencia cliente o riesgo):
- Resultados no negociables y prioridades relativas entre objetivos:

## Alcance y Supuestos
- Qué está dentro del alcance (procesos, segmentos, geografías, canales) con ejemplos concretos:
- Qué queda fuera del alcance y por qué (riesgo aceptado o fase futura):
- Supuestos críticos (operativos, regulatorios, técnicos) y cómo se validarán:
- Restricciones iniciales (presupuesto, fechas clave, contratos, staffing):

## Requerimientos Funcionales
- RF-01: Descripción detallada, actores involucrados, disparadores y resultado esperado.
- RF-02: Casos alternos, validaciones, reglas de negocio y eventos de error controlados.
- RF-03: Dependencias externas (APIs, batch, colas) y manejo de indisponibilidad.
- Historias de usuario de ejemplo con criterios de aceptación y métricas de éxito por flujo.

## Requerimientos No Funcionales
- Disponibilidad: objetivo, horarios críticos, ventanas de mantenimiento y SLO/SLA deseado.
- Desempeño: tiempos máximos de respuesta por flujo principal y cargas esperadas (picos, promedio).
- Seguridad y cumplimiento: controles, cifrado, auditoría, segregación de funciones y data residency.
- Observabilidad y soporte: métricas mínimas, alertas, tableros, playbooks de soporte L1/L2.
- Calidad: accesibilidad, usabilidad, compatibilidad de dispositivos y navegadores.

## Flujo de Usuario / Procesos
- Paso a paso de la experiencia principal (inicio a confirmación), variantes, excepciones y anulaciones.
- Puntos de fricción actuales y oportunidades de mejora cuantificadas.
- Mockups o referencias funcionales deseadas (si existen).

## Datos y Integraciones
- Principales entidades, atributos clave y reglas de calidad/catálogo de datos.
- Integraciones necesarias (sistemas origen/destino, protocolos, frecuencia, SLAs de integración).
- Datos sensibles involucrados y políticas de retención/mascarado.

## Riesgos y Suposiciones
- Riesgo 1: descripción, probabilidad, impacto, mitigación concreta y trigger de monitoreo.
- Riesgo 2: impacto esperado, dependencia asociada y plan de contingencia.
- Supuestos que requieren validación temprana y plan de fallback.

## Dependencias y Restricciones
- Tecnológicas, organizacionales, legales, de calendario y de terceros (licencias, contratos).
- Equipos involucrados y disponibilidad estimada.

## Métricas y KPIs
- Cómo se medirá el éxito en el corto/mediano plazo (adopción, revenue, ahorro, NPS, cumplimiento).
- Definición de línea base, meta, frecuencia de medición y responsable de seguimiento.

## Plan de Entregables y Gobernanza
- Roadmap tentativo por releases/iteraciones y criterios de “listo para producción”.
- Cadencia de gobernanza (comités, riesgos, cambios) y responsables.

## Próximos Pasos
- Acción | Responsable | Fecha objetivo | Resultado esperado | Riesgo si se retrasa.
""",
    "Architect": """# Plantilla de Documento - Arquitecto (completa y detallada)

## Resumen Ejecutivo
- Propósito de la arquitectura, problema que resuelve y decisiones irreversibles.
- Contexto operativo (volúmenes, criticidad, SLO/SLA actuales y deseados).
- Principios rectores (simplicidad, seguridad, resiliencia, costo, velocidad de cambio).
- Suposiciones de plataforma (cloud/on-prem, multi-región, compliance requerido).

## Vista de Solución
- Arquitectura lógica (componentes, responsabilidades, límites claros y contratos de datos).
- Integraciones externas (contratos, patrones de integración, idempotencia, backpressure).
- Flujos clave con narrativa de punta a punta, manejo de fallos y degradación controlada.
- Trade-offs principales (consistencia vs. disponibilidad, build vs. buy, time-to-market vs. robustez).

## Decisiones de Arquitectura (ADR)
- Decisión | Estado | Justificación | Alternativas evaluadas | Consecuencias | Fecha/Owner
- Decisión | Estado | Justificación | Alternativas evaluadas | Consecuencias | Fecha/Owner
- Riesgos asociados a cada decisión y señales tempranas para reevaluar.

## Diagramas Requeridos
1. Arquitectura (alto nivel + dependencias y dominios).
2. Base de Datos (entidades clave, relaciones, políticas de partición/retención).
3. Secuencia (flujos críticos, manejo de errores, timeouts, reintentos y circuit breakers).
4. Componentes (interfaces públicas, puertos/adaptadores, contratos de eventos y APIs).
5. Infraestructura (redes, seguridad perimetral, zonas de disponibilidad, HA/DR).

## Calidad y Operabilidad
- Escalabilidad: estrategias (horizontal/vertical), límites, pruebas de carga y planes de capacity.
- Disponibilidad y resiliencia: tolerancia a fallos, degradación controlada, reintentos y caos testing.
- Observabilidad: logs estructurados, métricas, trazas, tableros mínimos y SLO/SLA con alertas.
- Seguridad: autenticación/autorización, cifrado, gestión de secretos, cumplimiento normativo.
- Rendimiento: objetivos por flujo, patrones de caché/colas, políticas de expiración y warm-up.
- Mantenibilidad: modularidad, dominio claro, control de versiones de APIs, políticas de deprecación.

## Datos y Migración
- Modelo de datos maestro, dominios, ownership y linaje esperado.
- Estrategia de migración/evolución, plan de rollback y pruebas de reconciliación.
- Plan para datos históricos, cargas iniciales y ventanas de corte.

## Despliegue y Entrega
- Enfoque CI/CD, entornos, promovibilidad y requerimientos de seguridad en pipelines.
- Estrategia de infraestructura (cloud/on-prem, redes, HA, DR, RTO/RPO, zonas).
- Procedimientos de feature flags, dark launches, canary/blue-green y rollback.

## Recomendaciones y Roadmap
- Hitos técnicos, quick wins, deudas que se deben pagar y dependencias externas.
- Riesgos técnicos con mitigación, triggers de alerta temprana y responsables.
- Checklist de readiness para producción (pruebas, observabilidad, seguridad, soporte).
""",
    "Developer": """# Plantilla de Documento - Desarrollador

## Resumen Técnico
- Alcance de desarrollo:
- Suposiciones clave:

## Diseño Detallado
- Módulo 1:
  - Descripción
  - Interfaces
- Módulo 2:

## Estrategia de Implementación
- Historias/PBIs:
- Dependencias:

## Plan de Pruebas
- Unitarias:
- Integración:
- E2E:

## Checklist de Entrega
- [ ] Código documentado
- [ ] Pipelines actualizados
- [ ] Métricas observabilidad
- [ ] Plan de despliegue validado
""",
}


def ensure_document_templates() -> Dict[str, str]:
    """Return the default documentation templates for each agent."""
    templates: Dict[str, str] = {}
    for agent, template_body in TEMPLATE_DEFINITIONS.items():
        templates[f"{agent}/default.txt"] = template_body.strip() + "\n"
    logger.info("[Templates] Prepared %d documentation templates", len(templates))
    return templates


async def publish_templates_to_storage(files: Dict[str, str]) -> Dict[str, Any]:
    """Upload templates to storage-service so they exist in MinIO (idempotent)."""
    if not files:
        return {}

    payload = {
        "files": [
            {"path": path if path.startswith("templates/") else f"templates/{path}", "content": content}
            for path, content in files.items()
        ]
    }

    async with httpx.AsyncClient(timeout=30.0) as client:
        response = await client.post(
            f"{STORAGE_SERVICE_URL}/v1/templates/init",
            json=payload,
        )
        response.raise_for_status()
        return response.json()
