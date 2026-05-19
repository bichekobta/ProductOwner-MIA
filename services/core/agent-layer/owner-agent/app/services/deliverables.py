"""Deliverables construction services for PMO outputs."""

from datetime import datetime
from typing import Any, Dict

from ..schemas import ConversationState
from .risk_utils import normalize_risk_entries, risks_to_text_list


def build_deliverables(state: ConversationState, functional_diagram: str | None = None) -> Dict[str, Any]:
    """
    Build the PMO deliverables with business context and backlog structure.

    IMPORTANTE: El documento de requisitos ahora se enfoca en contexto de negocio.
    Las épicas/historias se envían por separado en el backlog.
    
    Args:
        state: Estado de la conversación del Owner Agent
        functional_diagram: Código Mermaid del diagrama funcional (opcional)
    """
    risks = [
        risk.model_dump()
        for risk in normalize_risk_entries(getattr(state, "risks", []))
    ]

    deliverables = {
        "requirements_doc": {
            "status": "completed",
            # Business Context fields
            "business_objective": state.business_objective,
            "target_users": state.target_users,
            "success_metrics": state.success_metrics,
            # Shared fields
            "summary": state.overview,
            "stakeholders": state.stakeholders,
            "constraints": state.constraints,
            "risks": risks,
            "open_questions": state.open_questions,
            # NOTE: epics are NOT included in requirements_doc anymore
            # They are sent separately via backlog
        },
        "user_stories": {
            "status": "completed",
            "epics": getattr(state, "epics", []),
            "total_epics": len(getattr(state, "epics", [])),
            "total_stories": sum(
                len(epic.get("user_stories", []))
                for epic in getattr(state, "epics", [])
                if isinstance(epic, dict)
            ),
        },
        "acceptance_criteria": {
            "status": "completed",
            "notes": "Ver criterios de aceptación en cada historia de usuario dentro de las épicas",
        },
    }
    
    # Agregar diagrama funcional si está disponible (similar a architect diagrams)
    if functional_diagram:
        deliverables["diagrams"] = {
            "functional": functional_diagram,
            "metadata": {
                "generated_at": datetime.utcnow().isoformat(),
                "type": "functional_flow",
            }
        }
    
    return deliverables


async def build_requirements_document(
    deliverables: Dict[str, Any],
    project_name: str,
    session_id: str,
    state_step: int,
    functional_diagram_markdown: str = "",
) -> str:
    """
    Render a Markdown business context document ready for MinIO storage.

    IMPORTANTE: Este documento ahora se enfoca en CONTEXTO DE NEGOCIO únicamente.
    Las épicas, historias y tareas se envían en el backlog pero NO en este documento.

    Args:
        deliverables: Entregables del Owner Agent
        project_name: Nombre del proyecto
        session_id: ID de sesión
        state_step: Paso/iteración actual
        functional_diagram_markdown: Diagrama funcional embebido (PNG base64 o Mermaid)
    """
    
    def format_multiline_field(text: str) -> str:
        """Formatea un campo de texto que puede tener múltiples líneas, sin agregar viñetas automáticas."""
        if not text or text.strip() in ["Pendiente", "No especificado", "Sin preguntas abiertas"]:
            return text
        
        text = text.strip()
        # Si tiene múltiples líneas, limpiar y formatear
        if '\n' in text:
            formatted_lines = []
            for line in text.split('\n'):
                line = line.strip()
                if line:
                    # Limpiar viñetas existentes para evitar duplicación
                    if line.startswith(('-', '•', '*', '+', '- ', '• ', '* ', '+ ')):
                        # Remover la viñeta y espacios
                        line = line.lstrip('-•*+ ').strip()
                    formatted_lines.append(line)
            return '\n'.join(formatted_lines)
        else:
            # Si es una sola línea, limpiar viñeta si la tiene
            if text.startswith(('-', '•', '*', '+', '- ', '• ', '* ', '+ ')):
                text = text.lstrip('-•*+ ').strip()
            return text
    
    requirements_doc = deliverables.get("requirements_doc", {}) or {}

    # Business Context fields
    business_objective_raw = requirements_doc.get("business_objective") or "No especificado"
    target_users_raw = requirements_doc.get("target_users") or "No especificado"
    success_metrics_raw = requirements_doc.get("success_metrics") or "No especificado"

    # Shared fields
    stakeholders_raw = requirements_doc.get("stakeholders") or "Pendiente"
    constraints_raw = requirements_doc.get("constraints") or "Pendiente"
    risk_entries = requirements_doc.get("risks") or []
    risks = risks_to_text_list(risk_entries)
    open_questions_raw = requirements_doc.get("open_questions") or "Sin preguntas abiertas"
    summary_raw = requirements_doc.get("summary") or "Pendiente"

    # Formatear campos que pueden ser multi-línea
    business_objective = format_multiline_field(business_objective_raw)
    target_users = format_multiline_field(target_users_raw)
    success_metrics = format_multiline_field(success_metrics_raw)
    stakeholders = format_multiline_field(stakeholders_raw if isinstance(stakeholders_raw, str) else "\n".join(stakeholders_raw))
    constraints = format_multiline_field(constraints_raw if isinstance(constraints_raw, str) else "\n".join(constraints_raw))
    open_questions = format_multiline_field(open_questions_raw if isinstance(open_questions_raw, str) else "\n".join(open_questions_raw))
    summary = format_multiline_field(summary_raw)

    generated_date = datetime.utcnow().strftime("%Y-%m-%d")

    lines: list[str] = [
        f"# Documento de Contexto de Negocio - {project_name}",
        "",
        f"**Fecha**: {generated_date}",
        "",
        "---",
        "",
        "## Objetivo del Proyecto",
        "",
        business_objective,
        "",
        "## Usuarios Objetivo",
        "",
        target_users,
        "",
        "## Métricas de Éxito",
        "",
        success_metrics,
        "",
        "## Resumen Ejecutivo",
        "",
        summary,
        "",
        "## Stakeholders",
        "",
        stakeholders,
        "",
        "## Restricciones y Consideraciones",
        "",
        constraints,
        "",
    ]

    if risks:
        lines.extend(
            [
                "## Riesgos Identificados",
                "",
            ]
        )
        for idx, risk in enumerate(risks, 1):
            lines.append(f"{idx}. {risk}")
        lines.append("")

    lines.extend(
        [
            "## Preguntas Abiertas",
            "",
            open_questions,
            "",
        ]
    )

    # Añadir diagrama funcional si está disponible
    if functional_diagram_markdown:
        lines.extend(
            [
                "---",
                "",
                "## Diagrama Funcional",
                "",
                "El siguiente diagrama ilustra el flujo funcional principal del sistema, mostrando:",
                "- Los actores principales que interactúan con la solución",
                "- Los módulos y componentes funcionales del sistema",
                "- Las relaciones e integraciones entre componentes",
                "- El flujo de datos e interacciones clave",
                "- Los sistemas externos o legacy con los que se integra",
                "- La arquitectura lógica de alto nivel de la solución",
                "- Los puntos de entrada y salida de información del sistema",
                "- Las capas funcionales organizadas según su propósito de negocio",
                "",
                functional_diagram_markdown,
                "",
            ]
        )

    lines.extend(
        [
            "---",
            "",
            "## Nota Importante",
            "",
            "Este documento contiene únicamente el **contexto de negocio** del proyecto.",
            "El backlog técnico (épicas, historias de usuario y tareas) se gestiona por separado",
            "y está disponible en Jira o en el sistema de gestión de proyectos correspondiente.",
        ]
    )

    return "\n".join(lines)
