"""Confluence integration module."""

import logging
from typing import Any, Dict, List

import httpx

from .exceptions import AtlassianIntegrationError

logger = logging.getLogger(__name__)


async def create_confluence_documentation(
    mcp_hub_url: str,
    space_key: str,
    title: str,
    deliverables: Dict[str, Any],
    session_id: str,
    markdown_content: str | None = None,
) -> Dict[str, Any]:
    """
    Create Confluence documentation page from agent deliverables.
    
    Args:
        mcp_hub_url: URL of MCP Hub service (e.g., http://mcp-hub:8001)
        space_key: Confluence space key (e.g., "PROJ")
        title: Page title
        deliverables: Agent deliverables with requirements_doc
        session_id: Session UUID for traceability
    
    Returns:
        {
            "page_id": "123456",
            "page_url": "https://your-domain.atlassian.net/wiki/spaces/PROJ/pages/123456",
            "title": "Requisitos - Proyecto XYZ"
        }
    
    Raises:
        AtlassianIntegrationError: If Confluence page creation fails
    """
    try:
        # Si se proporciona markdown_content, usarlo directamente (incluye diagrama funcional)
        if markdown_content:
            logger.info("Using provided markdown_content for Confluence page")
            final_markdown = markdown_content
        else:
            logger.info("Building formal markdown content from deliverables")
            requirements_doc = deliverables.get("requirements_doc", {}) or {}
            structured_backlog = deliverables.get("structured_backlog")
            user_stories = deliverables.get("user_stories")

            if not isinstance(structured_backlog, dict):
                structured_backlog = {}

            # Fallback al backlog incremental del Owner Agent
            if not structured_backlog.get("epics"):
                if isinstance(user_stories, dict) and user_stories.get("epics"):
                    structured_backlog = {"epics": user_stories.get("epics")}
                elif isinstance(requirements_doc, dict) and requirements_doc.get("epics"):
                    structured_backlog = {"epics": requirements_doc.get("epics")}

            epics = structured_backlog.get("epics", [])

            def format_section(value: Any, default: str = "Información no disponible.") -> str:
                """Return a formal paragraph/bullet list for different data types."""
                if isinstance(value, str):
                    text = value.strip()
                    if not text:
                        return default
                    
                    # Si tiene múltiples líneas, formatear como viñetas
                    if '\n' in text:
                        formatted_lines = []
                        for line in text.split('\n'):
                            line = line.strip()
                            if line:
                                # Si no empieza con viñeta, agregar una
                                if not line.startswith(('-', '•', '*', '+')):
                                    formatted_lines.append(f"- {line}")
                                else:
                                    formatted_lines.append(line)
                        return "\n".join(formatted_lines) if formatted_lines else default
                    else:
                        # Si es una sola línea no corta, agregar viñeta si no la tiene
                        if not text.startswith(('-', '•', '*', '+')):
                            return f"- {text}"
                        return text
                        
                if isinstance(value, (list, tuple, set)):
                    lines = []
                    for item in value:
                        if isinstance(item, dict):
                            dict_parts = [
                                f"{k}: {str(v).strip()}"
                                for k, v in item.items()
                                if str(v).strip()
                            ]
                            if dict_parts:
                                lines.append(f"- {'; '.join(dict_parts)}")
                        else:
                            text = str(item).strip()
                            if text:
                                # Agregar viñeta si no la tiene
                                if not text.startswith(('-', '•', '*', '+')):
                                    lines.append(f"- {text}")
                                else:
                                    lines.append(text)
                    return "\n".join(lines) if lines else default
                if isinstance(value, dict):
                    lines = []
                    for key, val in value.items():
                        val_text = str(val).strip()
                        if val_text:
                            lines.append(f"- {key}: {val_text}")
                    return "\n".join(lines) if lines else default
                return default

            def format_risks(risks: Any) -> str:
                """Render risks as a numbered list."""
                if not risks:
                    return "No se registraron riesgos."

                lines: List[str] = []
                for idx, risk in enumerate(risks, 1):
                    if isinstance(risk, dict):
                        name = (
                            risk.get("title")
                            or risk.get("name")
                            or f"Riesgo {idx}"
                        )
                        impact = risk.get("impact") or risk.get("severity")
                        probability = risk.get("probability")
                        mitigation = risk.get("mitigation") or risk.get("mitigation_plan")

                        qualifiers = []
                        if impact:
                            qualifiers.append(f"Impacto: {impact}")
                        if probability:
                            qualifiers.append(f"Probabilidad: {probability}")

                        entry = f"{idx}. {name}"
                        if qualifiers:
                            entry += f" ({'; '.join(qualifiers)})"
                        if mitigation:
                            entry += f". Mitigación propuesta: {mitigation}"
                        lines.append(entry)
                    else:
                        text = str(risk).strip()
                        if text:
                            lines.append(f"{idx}. {text}")

                return "\n".join(lines) if lines else "No se registraron riesgos."

            def build_requirements_section(epics_data: Any) -> List[str]:
                """Build the functional requirements section using epics/user stories."""
                if not epics_data:
                    return ["No se han definido funcionalidades en esta etapa."]

                lines: List[str] = []
                for epic_idx, epic in enumerate(epics_data, 1):
                    if not isinstance(epic, dict):
                        continue

                    epic_name = epic.get("name") or f"Épica {epic_idx}"
                    epic_desc = epic.get("description", "").strip()
                    business_value = epic.get("business_value", "").strip()
                    user_stories = epic.get("user_stories", [])

                    lines.append(f"### 7.{epic_idx} Épica: {epic_name}")
                    if epic_desc:
                        lines.append(epic_desc)
                    if business_value:
                        lines.append(f"Valor de negocio: {business_value}")
                    lines.append(f"Historias de usuario registradas: {len(user_stories)}")
                    lines.append("")

                    for story_idx, story in enumerate(user_stories, 1):
                        if not isinstance(story, dict):
                            continue

                        story_title = story.get("title") or f"Historia {story_idx}"
                        story_desc = story.get("description", "").strip()
                        acceptance_criteria = story.get("acceptance_criteria", [])
                        technical_tasks = story.get("technical_tasks", [])

                        lines.append(f"#### Historia {epic_idx}.{story_idx}: {story_title}")
                        if story_desc:
                            lines.append(story_desc)

                        if acceptance_criteria:
                            lines.append("Criterios de aceptación:")
                            for criterion in acceptance_criteria:
                                criterion_text = str(criterion).strip()
                                if criterion_text:
                                    lines.append(f"- {criterion_text}")

                        if technical_tasks:
                            lines.append("Tareas técnicas asociadas:")
                            for task in technical_tasks:
                                if not isinstance(task, dict):
                                    task_text = str(task).strip()
                                    if task_text:
                                        lines.append(f"- {task_text}")
                                    continue
                                task_title = task.get("title") or "Tarea técnica"
                                task_type = task.get("type")
                                estimate = task.get("estimate_hours")
                                task_desc = task.get("description", "").strip()

                                detail_parts = [task_title]
                                if task_type:
                                    detail_parts.append(f"Tipo: {task_type}")
                                if estimate:
                                    detail_parts.append(f"Estimación: {estimate}h")
                                lines.append(f"- {' | '.join(detail_parts)}")
                                if task_desc:
                                    lines.append(f"  Descripción: {task_desc}")
                        lines.append("")

                return lines or ["No se han definido funcionalidades en esta etapa."]

            summary = format_section(requirements_doc.get("summary"))
            business_objective = format_section(
                requirements_doc.get("business_objective"), "No especificado."
            )
            target_users = format_section(
                requirements_doc.get("target_users"), "No especificado."
            )
            success_metrics = format_section(
                requirements_doc.get("success_metrics"), "No especificado."
            )
            stakeholders = format_section(requirements_doc.get("stakeholders"), "Pendiente de definir.")
            constraints = format_section(requirements_doc.get("constraints"), "Pendiente de definir.")
            risks_section = format_risks(requirements_doc.get("risks"))
            open_questions = format_section(
                requirements_doc.get("open_questions"), "No hay preguntas abiertas registradas."
            )

            content_parts = [
                "# Documento de Contexto y Backlog",
                "",
                "## 1. Resumen Ejecutivo",
                "",
                summary,
                "",
                "## 2. Objetivo del Proyecto",
                "",
                business_objective,
                "",
                "## 3. Usuarios Objetivo",
                "",
                target_users,
                "",
                "## 4. Métricas de Éxito",
                "",
                success_metrics,
                "",
                "## 5. Stakeholders Clave",
                "",
                stakeholders,
                "",
                "## 6. Restricciones y Consideraciones",
                "",
                constraints,
                "",
                "## 7. Requisitos Funcionales",
                "",
            ]

            content_parts.extend(build_requirements_section(epics))

            content_parts.extend(
                [
                    "",
                    "## 8. Riesgos Identificados",
                    "",
                    risks_section,
                    "",
                    "## 9. Preguntas Abiertas",
                    "",
                    open_questions,
                    "",
                    "## 10. Metadatos",
                    "",
                    f"- Sesión: `{session_id}`",
                    "- Documento generado automáticamente por Owner Agent.",
                ]
            )

            final_markdown = "\n".join(content_parts)

        # Usar el markdown final (ya sea el proporcionado o el construido)
        content = final_markdown
        
        logger.info(f"📄 Creating Confluence page: '{title}' in space '{space_key}'")
        
        # Llamar a MCP Hub para crear página
        async with httpx.AsyncClient(timeout=1200.0) as client:
            response = await client.post(
                f"{mcp_hub_url}/mcp/tools/call",
                json={
                    "name": "create_confluence_page",
                    "arguments": {
                        "space_key": space_key,
                        "title": title,
                        "content": content,
                        "content_format": "markdown",
                    }
                }
            )
            
            response.raise_for_status()
            result = response.json()
            
            if not result.get("success"):
                error = result.get("error", "Unknown error")
                raise AtlassianIntegrationError(f"Confluence creation failed: {error}")
            
            page_data = result.get("result", {})
            # El MCP retorna "url" no "page_url"
            page_url = page_data.get("url") or page_data.get("page_url", "")
            page_id = page_data.get("id") or page_data.get("page_id", "")
            
            logger.info(f"✅ Confluence page created successfully: {page_url}")
            
            return {
                "page_id": page_id,
                "page_url": page_url,
                "url": page_url,  # Incluir ambos para compatibilidad
                "title": page_data.get("title", title),
            }
    
    except httpx.HTTPStatusError as e:
        logger.error(f"❌ HTTP {e.response.status_code} error creating Confluence page: {e}")
        raise AtlassianIntegrationError(f"HTTP {e.response.status_code}: {e}")
    except httpx.HTTPError as e:
        logger.error(f"❌ Network error creating Confluence page: {e}")
        raise AtlassianIntegrationError(f"Network error: {e}")
    except Exception as e:
        logger.error(f"❌ Unexpected error creating Confluence page: {e}", exc_info=True)
        raise AtlassianIntegrationError(f"Unexpected error: {e}")
