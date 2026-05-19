"""JSON schemas for backlog update structured outputs."""

from .summary_schemas import SUMMARY_RISK_ITEM, SUMMARY_TECH_TASK, SUMMARY_USER_STORY

# Reutilizar schemas comunes de summary
BACKLOG_RISK_ITEM = SUMMARY_RISK_ITEM
BACKLOG_TECH_TASK = SUMMARY_TECH_TASK
BACKLOG_USER_STORY = SUMMARY_USER_STORY

BACKLOG_EPIC = {
    "type": "object",
    "additionalProperties": False,
    "properties": {
        "name": {"type": "string"},
        "description": {"type": "string"},
        "business_value": {"type": "string"},
        "user_stories": {
            "type": "array",
            "items": BACKLOG_USER_STORY,
        },
    },
    "required": [
        "name",
        "description",
        "business_value",
        "user_stories",
    ],
}

BACKLOG_UPDATE_SCHEMA = {
    "type": "object",
    "additionalProperties": False,
    "properties": {
        "should_update": {
            "type": "boolean",
            "description": "Si hay información nueva que justifique actualizar el backlog o contexto",
        },
        "current_phase": {
            "type": "string",
            "description": "Fase actual de la conversación: 'business_context' o 'backlog_creation'",
        },
        # Business Context fields (Phase 1)
        "business_objective": {
            "type": "string",
            "description": "Objetivo principal del proyecto y problema de negocio que resuelve",
        },
        "target_users": {
            "type": "string",
            "description": "Usuarios objetivo y principales beneficiarios del proyecto",
        },
        "success_metrics": {
            "type": "string",
            "description": "Métricas o KPIs para medir el éxito del proyecto",
        },
        # Shared fields
        "overview": {
            "type": "string",
            "description": "Resumen ejecutivo del proyecto (actualizado o mantenido)",
        },
        "stakeholders": {
            "type": "array",
            "items": {"type": "string"},
            "description": "Lista de stakeholders identificados",
        },
        "constraints": {
            "type": "array",
            "items": {"type": "string"},
            "description": "Restricciones técnicas, presupuestarias o de tiempo",
        },
        "risks": {
            "type": "array",
            "description": "Riesgos identificados del proyecto (nombre, impacto, mitigación, etc.)",
            "items": BACKLOG_RISK_ITEM,
        },
        # Backlog fields (Phase 2)
        "epics": {
            "type": "array",
            "items": BACKLOG_EPIC,
            "description": "Épicas del proyecto (solo en fase backlog_creation)",
        },
        "open_questions": {
            "type": "array",
            "items": {"type": "string"},
            "description": "Preguntas pendientes de aclarar",
        },
        "update_reason": {
            "type": "string",
            "description": "Breve explicación de por qué se actualizó (o no) el backlog/contexto",
        },
    },
    "required": [
        "should_update",
        "current_phase",
        "business_objective",
        "target_users",
        "success_metrics",
        "overview",
        "stakeholders",
        "constraints",
        "risks",
        "epics",
        "open_questions",
        "update_reason",
    ],
}

