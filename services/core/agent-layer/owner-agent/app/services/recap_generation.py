"""Recap generation service for showing project summary before finalization."""

import logging
from typing import TYPE_CHECKING, Any, Dict
import re

if TYPE_CHECKING:
    from ..schemas import ConversationState

logger = logging.getLogger(__name__)


def _clean_llm_bullets(value: Any) -> Any:
    """
    Limpia bullets añadidos por el LLM ANTES de procesarlos.
    Se aplica recursivamente a todo el structured_summary, incluyendo línea por línea.
    """
    if isinstance(value, str):
        lines = value.split('\n')
        cleaned_lines = []
        for line in lines:
            cleaned_line = re.sub(r'^[-•*+\s]+', '', line.strip())
            cleaned_lines.append(cleaned_line)
        result = '\n'.join(cleaned_lines).strip()
        return result
    
    elif isinstance(value, list):
        # Aplicar limpieza a cada elemento de la lista
        return [_clean_llm_bullets(item) for item in value]
    
    elif isinstance(value, dict):
        # Aplicar limpieza a cada valor del diccionario
        return {key: _clean_llm_bullets(val) for key, val in value.items()}
    
    else:
        return value



def _format_text_block(value: Any) -> str:
    """Convert raw structured values (strings, lists, dicts) into readable text with proper bullet formatting."""
    if value is None:
        return ""

    if isinstance(value, str):
        text = value.strip()
        if not text:
            return ""
        
        # Si tiene múltiples líneas, formatear cada línea como viñeta
        if '\n' in text:
            formatted_lines = []
            for line in text.split('\n'):
                line = line.strip()
                # Ignorar líneas vacías o que son solo espacios
                if not line or line in ['-', '•', '*', '+']:
                    continue
                    
                # Si la línea contiene un patrón "Nombre: Descripción", formatear especialmente
                if ':' in line and not line.startswith(('-', '•', '*', '+')):
                    # Formato especial para stakeholders y restricciones
                    parts = line.split(':', 1)
                    if len(parts) == 2 and parts[0].strip() and parts[1].strip():
                        formatted_lines.append(f"- **{parts[0].strip()}**: {parts[1].strip()}")
                    else:
                        formatted_lines.append(f"- {line}")
                elif not line.startswith(('-', '•', '*', '+')):
                    formatted_lines.append(f"- {line}")
                else:
                    # Ya tiene viñeta, mantenerla
                    formatted_lines.append(line)
            return "\n".join(formatted_lines)
        else:
            # Una sola línea: agregar viñeta si no la tiene
            if not text.startswith(('-', '•', '*', '+')):
                return f"- {text}"
            return text

    if isinstance(value, (int, float)):
        return str(value)

    if isinstance(value, list):
        formatted_items = []
        for item in value:
            item_text = _format_text_block(item)
            if item_text and item_text.strip():
                formatted_items.append(item_text)
        return "\n".join(formatted_items).strip()

    if isinstance(value, dict):
        parts = []
        for dict_value in value.values():
            dict_text = _format_text_block(dict_value)
            if dict_text and dict_text.strip():
                parts.append(dict_text)
        return "\n".join(parts).strip()

    return str(value).strip()


async def generate_final_recap(
    state: "ConversationState",
    structured_summary: Dict[str, Any],
) -> str:
    """
    Generate a comprehensive recap of the project before asking for confirmation.

    This recap shows everything that will be created in Confluence and Jira.
    """
    # Limpiar bullets duplicados del LLM
    structured_summary = _clean_llm_bullets(structured_summary)
    recap_lines = [
        "## Recap del Proyecto",
        "",
        "He estructurado completamente tu proyecto basándome en nuestra conversación. ",
        "Antes de crear la documentación y el backlog en Confluence y Jira, déjame mostrarte un resumen:",
        "",
    ]

    # Overview
    overview = _format_text_block(structured_summary.get("overview", ""))
    if overview:
        recap_lines.append("### Resumen Ejecutivo")
        recap_lines.append(overview)
        recap_lines.append("")

    # Épicas y estadísticas
    epics = structured_summary.get("epics", [])
    if epics and isinstance(epics, list):
        total_epics = len(epics)
        total_stories = sum(
            len(epic.get("user_stories", []))
            for epic in epics
            if isinstance(epic, dict)
        )
        total_tasks = sum(
            len(story.get("technical_tasks", []))
            for epic in epics
            if isinstance(epic, dict)
            for story in epic.get("user_stories", [])
            if isinstance(story, dict)
        )

        recap_lines.append("### Estructura del Backlog")
        recap_lines.append(f"- **{total_epics} épicas** principales")
        recap_lines.append(f"- **{total_stories} historias** de usuario")
        recap_lines.append(f"- **{total_tasks} tareas** técnicas")
        recap_lines.append("")

        # Mostrar cada épica con resumen
        recap_lines.append("### Épicas Identificadas")
        recap_lines.append("")
        for idx, epic in enumerate(epics, 1):
            if isinstance(epic, dict):
                epic_name = epic.get("name", "Sin nombre")
                epic_desc = epic.get("description", "")
                epic_stories = epic.get("user_stories", [])
                epic_value = epic.get("business_value", "")

                recap_lines.append(f"**{idx}. {epic_name}**")
                if epic_desc:
                    # Truncar descripción larga
                    short_desc = (
                        epic_desc[:150] + "..." if len(epic_desc) > 150 else epic_desc
                    )
                    recap_lines.append(f"   {short_desc}")
                if epic_value:
                    recap_lines.append(f"   _Valor: {epic_value}_")
                recap_lines.append(f"   → {len(epic_stories)} historias de usuario")
                recap_lines.append("")

    # Stakeholders
    stakeholders_raw = _format_text_block(structured_summary.get("stakeholders", ""))
    if stakeholders_raw:
        # Filtrar líneas vacías del resultado
        stakeholders_lines = [line for line in stakeholders_raw.split('\n') if line.strip()]
        if stakeholders_lines:
            recap_lines.append("### Stakeholders Clave")
            recap_lines.extend(stakeholders_lines)
            recap_lines.append("")

    # Constraints
    constraints_raw = _format_text_block(structured_summary.get("constraints", ""))
    if constraints_raw:
        # Filtrar líneas vacías del resultado
        constraints_lines = [line for line in constraints_raw.split('\n') if line.strip()]
        if constraints_lines:
            recap_lines.append("### Restricciones Identificadas")
            recap_lines.extend(constraints_lines)
            recap_lines.append("")

    # Risks
    risks = structured_summary.get("risks", [])
    if risks and isinstance(risks, list) and len(risks) > 0:
        recap_lines.append("### Riesgos Principales")
        for risk in risks[:5]:  # Mostrar máximo 5 riesgos
            if isinstance(risk, dict):
                risk_name = risk.get("name", "")
                risk_impact = risk.get("impact", "")
                if risk_name:
                    recap_line = f"- **{risk_name}**"
                    if risk_impact:
                        recap_line += f" (Impacto: {risk_impact})"
                    recap_lines.append(recap_line)
        recap_lines.append("")

    # Open questions
    open_questions_raw = _format_text_block(structured_summary.get("open_questions", ""))
    if open_questions_raw:
        # Filtrar líneas vacías del resultado
        open_questions_lines = [line for line in open_questions_raw.split('\n') if line.strip()]
        if open_questions_lines:
            recap_lines.append("### Pendientes por Aclarar")
            recap_lines.extend(open_questions_lines)
            recap_lines.append("")

    # Final confirmation request
    recap_lines.append("---")
    recap_lines.append("")
    recap_lines.append("### Siguiente Paso")
    recap_lines.append("")
    recap_lines.append("Con tu aprobación, voy a crear:")
    recap_lines.append("1. **Documentación completa** en Confluence")
    recap_lines.append(
        "2. **Backlog estructurado** en Jira (épicas + historias + subtareas)"
    )
    recap_lines.append("3. **Handoff al Arquitecto** con toda la información")
    recap_lines.append("")
    recap_lines.append(
        "**¿Te parece correcto? ¿Quieres que proceda a crear todo esto?**"
    )
    recap_lines.append("")
    recap_lines.append(
        "_Si necesitas ajustar algo, dímelo ahora antes de crear los artefactos._"
    )

    return "\n".join(recap_lines).strip()
