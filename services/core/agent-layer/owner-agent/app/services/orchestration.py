"""Orchestration service for coordinating the complete conversation flow."""

import logging
import os
import re
import sys
from typing import Any, Dict, List, Optional

import httpx

# Add shared libraries to path (for atlassian_client)
sys.path.append("/app/shared")

from atlassian_client import AtlassianIntegrationError, create_atlassian_artifacts

# Add integration metadata helper
sys.path.insert(0, "/app/shared-integration")
from integration_metadata import update_project_integration_metadata

from ..config import MCP_HUB_URL, STORAGE_SERVICE_URL
from ..schemas import ConversationResponse, ConversationState
from .backlog_management import update_backlog_incrementally
from .completion_detection import user_requests_completion
from .confirmation_detection import user_confirms_creation
from .context_utils import (
    build_document_context_summary,
    extract_project_id,
    format_section,
)
from .conversation_generation import generate_owner_followup
from .deliverables import build_deliverables, build_requirements_document
from .diagram_generator import embed_functional_diagram_in_markdown
from .json_parsing import extract_json_block
from .llm_client import call_llm_chat
from .persistence import upload_owner_requirements_artifact
from .phase_detection import should_transition_to_backlog_phase
from .recap_generation import generate_final_recap
from .risk_utils import normalize_risk_entries, risks_to_text_list
from .state_management import (
    append_message,
    conversation_as_transcript,
    hydrate_state_from_project_context,
)
from .summarization import summarize_conversation

logger = logging.getLogger(__name__)


def _get_source_from_context_item(item: Any) -> Optional[str]:
    """Extract source/source_type from retrieved context entries."""
    if item is None:
        return None
    if isinstance(item, dict):
        metadata = item.get("metadata")
        if not isinstance(metadata, dict):
            metadata = {}
        source = (
            item.get("source")
            or item.get("source_type")
            or metadata.get("source")
            or metadata.get("source_type")
        )
    else:
        source = getattr(item, "source", None) or getattr(item, "source_type", None)
    return str(source).upper() if source else None


def _structured_summary_from_state(state: ConversationState) -> Dict[str, Any]:
    """Build structured recap data directly from the accumulated state/backlog."""
    return {
        "overview": state.overview or "",
        "stakeholders": state.stakeholders or "",
        "constraints": state.constraints or "",
        "risks": state.risks or [],
        "epics": state.epics or [],
        "open_questions": state.open_questions or "",
    }


def _should_skip_backlog_update(
    project_context: Optional[Dict[str, Any]], current_phase: Optional[str]
) -> bool:
    """
    Detect whether backlog updates should be skipped because the focus is a high-priority attachment.

    Solo aplicamos este bloqueo durante la fase de business_context; una vez que
    el Owner entra a backlog_creation debemos generar el backlog incremental sin
    importar que el contexto provenga de adjuntos prioritarios.
    """
    if current_phase == "backlog_creation":
        return False

    if not project_context:
        return False

    if not project_context.get("has_document_context"):
        return False

    context_priority = str(project_context.get("context_priority", "")).upper()
    if context_priority != "HIGH":
        return False

    retrieved = project_context.get("retrieved_context")
    if not isinstance(retrieved, list) or not retrieved:
        return True

    sources = [_get_source_from_context_item(item) for item in retrieved]
    return any(source == "CONVERSATION_ATTACHMENT" for source in sources)




async def owner_reply(
    state: ConversationState,
    user_message: str,
    project_context: Dict[str, Any] | None,
) -> ConversationResponse:
    """Main function that orchestrates the conversation turn. Handles post-completion messages, detects completion, generates summary, builds deliverables, uploads to MinIO, integrates Atlassian (Confluence + Jira), updates incremental backlog, returns ConversationResponse."""
    hydrate_state_from_project_context(state, project_context)

    append_message(state, "user", user_message)
    state.step += 1

    # Apply conversation compression if needed to prevent token overflow
    # This maintains context in long conversations (25+ messages)
    try:
        from .incremental_memory import maybe_compress_conversation
        await maybe_compress_conversation(state, call_llm_chat)
        logger.debug(
            "[OwnerAgent] Conversation compression check completed | session=%s | messages=%d",
            state.session_id,
            len(state.conversation),
        )
    except Exception as compression_error:
        logger.warning(
            "[OwnerAgent] Conversation compression failed (non-critical) | session=%s | error=%s",
            state.session_id,
            compression_error,
        )

    messages: List[str] = []
    handoff_ready = False
    deliverables: Dict[str, Any] | None = None
    next_agent: Optional[str] = None
    backlog_update_dict: Optional[Dict[str, Any]] = None

    skip_backlog_update = _should_skip_backlog_update(project_context, state.current_phase)

    # Mantener el backlog sincronizado ANTES de generar la respuesta,
    # de modo que el mensaje del asistente y el panel estructurado estén alineados.
    if not state.completed:
        if skip_backlog_update:
            logger.info(
                "[OwnerAgent] Skipping incremental backlog update due to high-priority document context | session=%s",
                state.session_id,
            )
        else:
            try:
                logger.info(
                    "[OwnerAgent] Attempting incremental backlog update | session=%s",
                    state.session_id,
                )
                document_context_summary = build_document_context_summary(project_context)

                backlog_update = await update_backlog_incrementally(
                    state,
                    project_context,
                    call_llm_chat,
                    extract_json_block,
                    conversation_as_transcript,
                    document_context=document_context_summary,
                )

                if backlog_update:
                    backlog_update_dict = {
                        "current_phase": backlog_update.current_phase,
                        # Business Context fields
                        "business_objective": backlog_update.business_objective,
                        "target_users": backlog_update.target_users,
                        "success_metrics": backlog_update.success_metrics,
                        # Shared fields
                        "overview": backlog_update.overview,
                        "stakeholders": backlog_update.stakeholders,
                        "constraints": backlog_update.constraints,
                        "risks": backlog_update.risks,
                        # Backlog fields
                        "epics": [epic.model_dump() for epic in backlog_update.epics],
                        "open_questions": backlog_update.open_questions,
                        "update_reason": backlog_update.update_reason,
                        # Statistics
                        "total_epics": len(backlog_update.epics),
                        "total_stories": sum(
                            len(epic.user_stories) for epic in backlog_update.epics
                        ),
                        "total_tasks": sum(
                            len(story.technical_tasks)
                            for epic in backlog_update.epics
                            for story in epic.user_stories
                        ),
                    }
                    
                    # 🔥 Agregar datos de Atlassian si están disponibles en deliverables
                    if hasattr(state, '_temp_atlassian_result'):
                        atlassian_data = state._temp_atlassian_result
                        if atlassian_data and atlassian_data.get("success"):
                            # Agregar URLs de Confluence
                            if atlassian_data.get("confluence"):
                                confluence_info = atlassian_data["confluence"]
                                backlog_update_dict["confluence_url"] = (
                                    confluence_info.get("page_url") or confluence_info.get("url", "")
                                )
                                backlog_update_dict["confluence_title"] = confluence_info.get(
                                    "title", "Documento de Requisitos"
                                )
                            
                            # Agregar URLs de Jira
                            if atlassian_data.get("jira"):
                                jira_info = atlassian_data["jira"]
                                epics_list = jira_info.get("epics", [])
                                
                                # Extraer URL del backlog desde el primer epic
                                if epics_list and len(epics_list) > 0:
                                    first_epic_url = epics_list[0].get("epic_url", "")
                                    if first_epic_url:
                                        match = re.match(r'(https://[^/]+)/{1,2}browse/([A-Z0-9]+)-\d+', first_epic_url)
                                        if match:
                                            base_domain = match.group(1)
                                            project_key = match.group(2)
                                            backlog_update_dict["jira_backlog_url"] = f"{base_domain}/browse/{project_key}"
                                            backlog_update_dict["jira_url"] = f"{base_domain}/browse/{project_key}"
                    
                    logger.info(
                        "[OwnerAgent] Backlog updated successfully | session=%s | epics=%d | stories=%d | tasks=%d",
                        state.session_id,
                        backlog_update_dict["total_epics"],
                        backlog_update_dict["total_stories"],
                        backlog_update_dict["total_tasks"],
                    )
                else:
                    logger.info(
                        "[OwnerAgent] No backlog update needed this turn | session=%s",
                        state.session_id,
                    )
            except Exception as backlog_exc:
                logger.error(
                    "[OwnerAgent] Backlog update failed (non-critical) | session=%s | error=%s",
                    state.session_id,
                    backlog_exc,
                    exc_info=True,
                )

    if state.completed:
        logger.info(
            "[OwnerAgent] Received message after completion | session=%s",
            state.session_id,
        )
        messages.append(
            "Ya he recopilado toda la información necesaria y he compartido el resumen con el Arquitecto. "
            "Si necesitas añadir algo más, házmelo saber y actualizo el documento."
        )
    else:
        try:
            # NUEVO FLUJO: Primero verificar si estamos esperando confirmación
            if state.awaiting_confirmation:
                logger.info(
                    "[OwnerAgent] Checking user confirmation | session=%s",
                    state.session_id,
                )

                if await user_confirms_creation(state, user_message, call_llm_chat):
                    logger.info(
                        "[OwnerAgent] User confirmed creation - CREATING ARTIFACTS | session=%s",
                        state.session_id,
                    )
                    # Usuario confirmó, proceder a crear todo
                    state.awaiting_confirmation = False
                    state.completed = True
                    handoff_ready = True

                    # El resumen ya está en el estado (generado cuando mostramos el recap)
                    # REGENERAR el diagrama funcional con el contexto COMPLETO y FINAL
                    # Esto sobrescribe el diagrama de la transición de fase con uno más preciso
                    functional_diagram_markdown = ""
                    functional_diagram_mermaid = None
                    try:
                        logger.info(
                            "[OwnerAgent] Generating FINAL functional diagram with complete context | session=%s",
                            state.session_id,
                        )
                        # Generar el diagrama Mermaid con todo el contexto completo
                        from .diagram_generator import generate_functional_diagram
                        functional_diagram_mermaid = await generate_functional_diagram(
                            state, project_context
                        )
                        
                        # ACTUALIZAR el estado con el diagrama final (sobrescribe el de la transición)
                        if functional_diagram_mermaid:
                            state.functional_diagram = functional_diagram_mermaid
                            logger.info(
                                "[OwnerAgent] Final functional diagram saved to state | session=%s | length=%d",
                                state.session_id,
                                len(functional_diagram_mermaid),
                            )
                        
                        # Generar también la versión embebida para el documento de Confluence
                        functional_diagram_markdown = (
                            await embed_functional_diagram_in_markdown(
                                state, project_context
                            )
                        )
                        logger.info(
                            "[OwnerAgent] Final functional diagram generated | session=%s | mermaid_length=%d | markdown_length=%d",
                            state.session_id,
                            len(functional_diagram_mermaid) if functional_diagram_mermaid else 0,
                            len(functional_diagram_markdown),
                        )
                    except Exception as diagram_error:
                        logger.error(
                            "Failed to generate final functional diagram | session=%s | error=%s",
                            state.session_id,
                            diagram_error,
                            exc_info=True,
                        )
                        # Si falla, intentar usar el diagrama de la transición como fallback
                        if state.functional_diagram:
                            logger.info(
                                "[OwnerAgent] Using transition diagram as fallback | session=%s",
                                state.session_id,
                            )
                            functional_diagram_mermaid = state.functional_diagram
                            functional_diagram_markdown = f"```mermaid\n{functional_diagram_mermaid}\n```"
                        # Si no hay ninguno, continuar sin el diagrama
                    
                    # Proceder a la creación de artefactos (incluyendo diagrama en deliverables)
                    deliverables = build_deliverables(state, functional_diagram_mermaid)
                    if "requirements_doc" in deliverables:
                        deliverables["requirements_doc"]["raw_transcript"] = (
                            conversation_as_transcript(state)
                        )

                    # Upload structured requirements to MinIO
                    owner_artifact = None
                    try:
                        resolved_project_name = (
                            project_context.get("project_name", "Proyecto")
                            if project_context
                            else "Proyecto"
                        )
                        project_id = extract_project_id(
                            project_context, state.session_id
                        )
                        requirements_markdown = await build_requirements_document(
                            deliverables,
                            resolved_project_name,
                            state.session_id,
                            state.step,
                            functional_diagram_markdown,
                        )
                        if requirements_markdown:
                            safe_project = (
                                re.sub(
                                    r"[^a-zA-Z0-9_-]+",
                                    "_",
                                    resolved_project_name.lower(),
                                )
                                or "proyecto"
                            )
                            filename = f"{safe_project}_{state.session_id}_requirements_v{state.step}.md"
                            owner_artifact = await upload_owner_requirements_artifact(
                                project_id=project_id,
                                filename=filename,
                                document_content=requirements_markdown,
                                state=state,
                                project_name=resolved_project_name,
                            )
                            if owner_artifact:
                                deliverables.setdefault("requirements_doc", {})[
                                    "artifact"
                                ] = owner_artifact
                    except Exception as artifact_error:
                        logger.error(
                            "Failed to persist Owner requirements in MinIO | session=%s | error=%s",
                            state.session_id,
                            artifact_error,
                            exc_info=True,
                        )

                    # Atlassian integration: Create documentation in Confluence and Jira
                    atlassian_result = None
                    if project_context:
                        project_key = project_context.get("project_key")
                        space_key = project_context.get("space_key")
                        project_name = project_context.get("project_name")

                        # Si project_name no está disponible, intentar obtenerlo de session_context
                        if not project_name or project_name == "Proyecto":
                            session_context = project_context.get("session_context", {})
                            project_name = (
                                session_context.get("project_name")
                                or project_name
                                or "Proyecto"
                            )

                        logger.info(
                            f"📋 Atlassian integration | project_name='{project_name}' | "
                            f"project_key='{project_key}' | space_key='{space_key}'"
                        )

                        # Extract project_id and user_id for vault credential resolution
                        vault_project_id = project_context.get("project_id")
                        vault_user_id = project_context.get("user_id")

                        if project_key and space_key:
                            logger.info(
                                f"Starting Atlassian integration for project: {project_name}"
                            )

                            # CREAR ESPACIO DE CONFLUENCE SOLO UNA VEZ cuando el Owner termina
                            try:
                                logger.info(
                                    f"📦 Creating Confluence space '{space_key}' for project '{project_name}'"
                                )
                                async with httpx.AsyncClient(timeout=60.0) as client:
                                    space_response = await client.post(
                                        f"{MCP_HUB_URL}/mcp/tools/call",
                                        json={
                                            "name": "create_confluence_space",
                                            "arguments": {
                                                "key": space_key,
                                                "name": project_name,
                                                "description": f"Space for project: {project_name}",
                                                "space_type": "global",
                                            },
                                        },
                                    )
                                    space_response.raise_for_status()
                                    space_result = space_response.json()
                                    if space_result.get("success"):
                                        logger.info(
                                            f"✅ Confluence space created: {space_key} - {project_name}"
                                        )
                                        import asyncio

                                        await asyncio.sleep(1)
                                    else:
                                        error = space_result.get(
                                            "error", "Unknown error"
                                        )
                                        if "already exists" in error.lower():
                                            logger.info(
                                                f"ℹ️  Confluence space '{space_key}' already exists"
                                            )
                                        else:
                                            logger.warning(
                                                f"⚠️  Could not create space: {error}, but will try to create page anyway"
                                            )
                            except httpx.TimeoutException as space_timeout:
                                logger.warning(
                                    f"⚠️  Timeout creating Confluence space '{space_key}': {space_timeout}. "
                                    f"Will try to create page anyway (space might already exist)."
                                )
                            except Exception as space_error:
                                logger.warning(
                                    f"⚠️  Could not create Confluence space '{space_key}': {space_error}. "
                                    f"Will try to create page anyway (space might already exist)."
                                )

                            try:
                                # Owner Agent creates both Confluence and Jira
                                atlassian_result = await create_atlassian_artifacts(
                                    mcp_hub_url=MCP_HUB_URL,
                                    project_key=project_key,
                                    space_key=space_key,
                                    deliverables=deliverables,
                                    session_id=state.session_id,
                                    project_name=project_name,
                                    create_confluence=True,
                                    create_jira=True,
                                    vault_project_id=vault_project_id,
                                    vault_user_id=vault_user_id,
                                    markdown_content=requirements_markdown,
                                )

                                deliverables["atlassian"] = atlassian_result
                                
                                # 🔥 Guardar en estado temporal para usarlo en backlog_update_dict
                                state._temp_atlassian_result = atlassian_result

                                if atlassian_result.get("success"):
                                    logger.info(
                                        "Atlassian integration completed successfully"
                                    )
                                    
                                    # 🔥 Update project metadata with integration keys for cascading delete
                                    try:
                                        project_id = extract_project_id(
                                            project_context, state.session_id
                                        )
                                        
                                        if project_id:
                                            # Extract Jira project key (already have it as parameter)
                                            jira_key = project_key
                                            
                                            # Extract Confluence space key (already have it as parameter)
                                            confluence_key = space_key
                                            
                                            # Extract GitHub repo URL from Atlassian result if available
                                            github_repo = None
                                            if atlassian_result.get("github"):
                                                github_data = atlassian_result.get("github", {})
                                                # Try different possible field names for GitHub URL
                                                github_repo = (
                                                    github_data.get("repo_url") or
                                                    github_data.get("url") or
                                                    github_data.get("github_url") or
                                                    github_data.get("repository_url")
                                                )
                                                if github_repo:
                                                    logger.info(
                                                        "[OwnerAgent] Extracted GitHub repo URL: %s",
                                                        github_repo,
                                                    )
                                            
                                            success = await update_project_integration_metadata(
                                                project_id=str(project_id),
                                                jira_project_key=jira_key,
                                                confluence_space_key=confluence_key,
                                                github_repo_url=github_repo,
                                            )
                                            
                                            if success:
                                                logger.info(
                                                    "[OwnerAgent] Integration metadata saved | project_id=%s | jira=%s | confluence=%s | github=%s",
                                                    project_id,
                                                    jira_key,
                                                    confluence_key,
                                                    bool(github_repo),
                                                )
                                            else:
                                                logger.warning(
                                                    "[OwnerAgent] Failed to save integration metadata | project_id=%s",
                                                    project_id,
                                                )
                                        else:
                                            logger.warning(
                                                "[OwnerAgent] Could not extract project_id to save integration metadata"
                                            )
                                    except Exception as metadata_error:
                                        logger.error(
                                            "[OwnerAgent] Error saving integration metadata: %s",
                                            metadata_error,
                                            exc_info=True,
                                        )
                                        # Non-critical error, continue
                                else:
                                    logger.warning(
                                        f"Atlassian integration completed with errors: {atlassian_result.get('errors')}"
                                    )

                            except AtlassianIntegrationError as e:
                                logger.error(
                                    f"Atlassian integration error: {e}", exc_info=True
                                )
                                deliverables["atlassian"] = {
                                    "success": False,
                                    "errors": [str(e)],
                                }
                            except Exception as e:
                                logger.error(
                                    f"Unexpected error in Atlassian integration: {e}",
                                    exc_info=True,
                                )
                                deliverables["atlassian"] = {
                                    "success": False,
                                    "errors": [f"Unexpected error: {str(e)}"],
                                }
                        else:
                            logger.warning(
                                f"Skipping Atlassian integration: project_key={project_key}, space_key={space_key}"
                            )
                    else:
                        logger.warning(
                            "No project_context provided, skipping Atlassian integration"
                        )

                    next_agent = "architect"

                    # Build final summary message
                    summary_lines = [
                        "¡Excelente! He estructurado completamente tu proyecto.",
                        "",
                    ]

                    # Resumen ejecutivo
                    if state.overview:
                        summary_lines.append("**RESUMEN EJECUTIVO**")
                        summary_lines.append(state.overview)
                        summary_lines.append("")

                    # Épicas y estadísticas
                    if state.epics and isinstance(state.epics, list):
                        total_epics = len(state.epics)
                        total_stories = sum(
                            len(epic.get("user_stories", []))
                            for epic in state.epics
                            if isinstance(epic, dict)
                        )
                        total_tasks = sum(
                            len(story.get("technical_tasks", []))
                            for epic in state.epics
                            if isinstance(epic, dict)
                            for story in epic.get("user_stories", [])
                            if isinstance(story, dict)
                        )

                        summary_lines.append("**ESTRUCTURA DEL PROYECTO**")
                        summary_lines.append(f"• {total_epics} épicas principales")
                        summary_lines.append(f"• {total_stories} historias de usuario")
                        summary_lines.append(f"• {total_tasks} tareas técnicas")
                        summary_lines.append("")

                        # Mostrar cada épica con sus historias
                        summary_lines.append("**ÉPICAS Y HISTORIAS**")
                        for idx, epic in enumerate(state.epics, 1):
                            if isinstance(epic, dict):
                                epic_name = epic.get("name", "Sin nombre")
                                epic_stories = epic.get("user_stories", [])
                                epic_value = epic.get("business_value", "")

                                summary_lines.append(
                                    f"\n**Épica {idx}: {epic_name}**\n \n"
                                )
                                if epic_value:
                                    summary_lines.append(
                                        f"Valor de negocio: {epic_value}\n"
                                    )
                                summary_lines.append(
                                    f"Historias ({len(epic_stories)}):\n"
                                )

                                for story_idx, story in enumerate(epic_stories[:3], 1):
                                    if isinstance(story, dict):
                                        story_title = story.get("title", "Sin título")
                                        priority = story.get("priority", "Media")
                                        points = story.get("estimate_story_points", "?")
                                        summary_lines.append(
                                            f"    {story_idx}. {story_title}"
                                        )
                                        summary_lines.append(
                                            f"       • Prioridad: {priority} | Story Points: {points}"
                                        )

                                if len(epic_stories) > 3:
                                    summary_lines.append(
                                        f"    ... y {len(epic_stories) - 3} historias más"
                                    )

                        summary_lines.append("")

                    # Otros elementos con formato mejorado
                    if state.stakeholders:
                        summary_lines.append("**STAKEHOLDERS**")
                        # Format stakeholders as sub-bullets
                        stakeholders_text = state.stakeholders.strip()
                        if '\n' in stakeholders_text:
                            for line in stakeholders_text.split('\n'):
                                line = line.strip()
                                if line and not line.startswith('-') and not line.startswith('•'):
                                    summary_lines.append(f"  - {line}")
                                elif line:
                                    summary_lines.append(f"  {line}")
                        else:
                            summary_lines.append(f"  - {stakeholders_text}")
                        summary_lines.append("")

                    if state.constraints:
                        summary_lines.append("**RESTRICCIONES**")
                        # Format constraints as sub-bullets
                        constraints_text = state.constraints.strip()
                        if '\n' in constraints_text:
                            for line in constraints_text.split('\n'):
                                line = line.strip()
                                if line and not line.startswith('-') and not line.startswith('•'):
                                    summary_lines.append(f"  - {line}")
                                elif line:
                                    summary_lines.append(f"  {line}")
                        else:
                            summary_lines.append(f"  - {constraints_text}")
                        summary_lines.append("")

                    if state.risks:
                        summary_lines.append("**RIESGOS IDENTIFICADOS**")
                        risks_text = format_section(risks_to_text_list(state.risks))
                        # Format risks as sub-bullets
                        if '\n' in risks_text:
                            for line in risks_text.split('\n'):
                                line = line.strip()
                                if line and not line.startswith('-') and not line.startswith('•'):
                                    summary_lines.append(f"  - {line}")
                                elif line:
                                    summary_lines.append(f"  {line}")
                        else:
                            summary_lines.append(f"  - {risks_text}")
                        summary_lines.append("")

                    if state.open_questions:
                        summary_lines.append("**PENDIENTES POR ACLARAR**")
                        # Format open questions as sub-bullets
                        questions_text = state.open_questions.strip()
                        if '\n' in questions_text:
                            for line in questions_text.split('\n'):
                                line = line.strip()
                                if line and not line.startswith('-') and not line.startswith('•'):
                                    summary_lines.append(f"  - {line}")
                                elif line:
                                    summary_lines.append(f"  {line}")
                        else:
                            summary_lines.append(f"  - {questions_text}")
                        summary_lines.append("")

                    # Add Atlassian info if available
                    if atlassian_result and atlassian_result.get("success"):
                        logger.info(f"[OwnerAgent] Full atlassian_result: {atlassian_result}")
                        
                        summary_lines.append("")
                        summary_lines.append("---")
                        summary_lines.append("")
                        summary_lines.append(
                            "**Documentación y Backlog creados en Atlassian:**"
                        )
                        summary_lines.append("")

                        if atlassian_result.get("confluence"):
                            confluence_data = atlassian_result["confluence"]
                            # Intentar ambos campos: "page_url" (antiguo) y "url" (actual del MCP)
                            conf_url = confluence_data.get("page_url") or confluence_data.get("url", "")
                            conf_title = confluence_data.get(
                                "title", "Documento de Requisitos"
                            )
                            
                            logger.info(f"[OwnerAgent] Confluence data: {confluence_data}")
                            logger.info(f"[OwnerAgent] Confluence URL found: {conf_url}")
                            
                            summary_lines.append(
                                "• **Confluence**: Documento de requisitos creado"
                            )
                            summary_lines.append(f"  - Título: {conf_title}")
                            if conf_url:
                                summary_lines.append(f"  - [Ver documento en confluence]({conf_url})")
                            else:
                                logger.warning(f"[OwnerAgent] Confluence created but no URL in response | session={state.session_id} | data={confluence_data}")
                            summary_lines.append("")

                        if atlassian_result.get("jira"):
                            jira_data = atlassian_result["jira"]
                            logger.info(f"[OwnerAgent] Jira data structure: {jira_data}")
                            
                            total_epics = jira_data.get("total_epics", 0)
                            total_stories = jira_data.get("total_stories", 0)
                            total_subtasks = jira_data.get("total_subtasks", 0)
                            epics_list = jira_data.get("epics", [])
                            
                            logger.info(f"[OwnerAgent] Jira total_epics: {total_epics}, epics_list length: {len(epics_list) if epics_list else 0}")

                            if total_epics > 0:
                                summary_lines.append(
                                    "• **Jira**: Estructura completa creada"
                                )
                                summary_lines.append(f"  - {total_epics} épicas")
                                summary_lines.append(
                                    f"  - {total_stories} historias de usuario"
                                )
                                summary_lines.append(
                                    f"  - {total_subtasks} subtareas técnicas"
                                )
                                
                                # Construir link al proyecto Jira (usando browse que siempre funciona)
                                if epics_list and len(epics_list) > 0:
                                    first_epic_url = epics_list[0].get("epic_url", "")
                                    if first_epic_url:
                                        # Extraer base URL y project key del epic_url
                                        # epic_url format: https://domain.atlassian.net//browse/KEY-123 (note: puede tener // antes de browse)
                                        # Usar regex que maneje múltiples slashes
                                        match = re.match(r'(https://[^/]+)/{1,2}browse/([A-Z0-9]+)-\d+', first_epic_url)
                                        logger.info(f"[OwnerAgent] URL parsing - first_epic_url: {first_epic_url}, match: {match}")
                                        if match:
                                            base_domain = match.group(1)
                                            project_key = match.group(2)
                                            # Usar browse del project key que te lleva a la vista del proyecto
                                            project_url = f"{base_domain}/browse/{project_key}"
                                            logger.info(f"[OwnerAgent] Generated Jira URL: {project_url}")
                                            summary_lines.append(f"  - [Ver backlog en Jira]({project_url})")
                                        else:
                                            logger.warning(f"[OwnerAgent] Regex did not match URL: {first_epic_url}")
                                
                                summary_lines.append("")

                                for epic in epics_list:
                                    epic_name = epic.get("name", "Sin nombre")
                                    epic_stories = epic.get("stories_count", 0)
                                    epic_subtasks = epic.get("subtasks_count", 0)

                                    summary_lines.append(f"  **{epic_name}**")
                                    summary_lines.append(
                                        f"     • {epic_stories} historias con {epic_subtasks} subtareas"
                                    )

                        summary_lines.append("")

                        if atlassian_result.get("errors"):
                            summary_lines.append(
                                "_Algunos elementos no se pudieron crear:_"
                            )
                            for error in atlassian_result["errors"]:
                                summary_lines.append(f"  - {error}")
                            summary_lines.append("")

                    summary_lines.append(
                        "Enviaré esto al Arquitecto para que continúe con la propuesta técnica."
                    )

                    assistant_message = "\n".join(summary_lines).strip()
                    append_message(state, "assistant", assistant_message)
                    messages.append(assistant_message)
                else:
                    logger.info(
                        "[OwnerAgent] User did not confirm or wants changes | session=%s",
                        state.session_id,
                    )
                    # Usuario no confirmó o quiere hacer cambios
                    state.awaiting_confirmation = False
                    state.recap_shown = False

                    assistant_message = (
                        "Entiendo. ¿Qué te gustaría ajustar o cambiar antes de proceder? "
                        "Podemos modificar épicas, historias, o cualquier aspecto del proyecto."
                    )
                    append_message(state, "assistant", assistant_message)
                    messages.append(assistant_message)

            elif await user_requests_completion(state, user_message, call_llm_chat):
                logger.info(
                    "[OwnerAgent] User requested completion (detected by LLM) - SHOWING RECAP | session=%s",
                    state.session_id,
                )

                # NUEVO FLUJO: Generar resumen pero NO completar aún
                # Primero mostrar el recap y esperar confirmación
                structured = _structured_summary_from_state(state)

                current_epics = structured.get("epics") or []
                has_incremental_backlog = bool(
                    current_epics and isinstance(current_epics, list)
                )

                if not has_incremental_backlog:
                    logger.info(
                        "[OwnerAgent] No incremental backlog available, summarizing conversation | session=%s",
                        state.session_id,
                    )
                    structured = await summarize_conversation(
                        state, project_context or {}, call_llm_chat
                    )
                    current_epics = structured.get("epics") or []
                    has_incremental_backlog = bool(
                        current_epics and isinstance(current_epics, list)
                    )

                # Actualizar el estado TEMPORALMENTE para generar el recap
                state.overview = format_section(structured.get("overview"))
                state.stakeholders = format_section(structured.get("stakeholders"))
                state.constraints = format_section(structured.get("constraints"))
                state.risks = normalize_risk_entries(structured.get("risks", []))

                if has_incremental_backlog:
                    logger.info(
                        "[OwnerAgent] Preserving incremental backlog for recap | session=%s | epics=%d",
                        state.session_id,
                        len(current_epics),
                    )
                    structured["epics"] = current_epics

                open_questions = format_section(structured.get("open_questions"))
                state.open_questions = open_questions

                # Generar el RECAP (sin crear nada aún)
                recap_message = await generate_final_recap(state, structured)

                # Marcar que estamos esperando confirmación
                state.awaiting_confirmation = True
                state.recap_shown = True

                # NO marcar como completado aún
                # state.completed = False  # Ya es False por defecto

                logger.info(
                    "[OwnerAgent] Recap shown, awaiting user confirmation | session=%s",
                    state.session_id,
                )

                append_message(state, "assistant", recap_message)
                messages.append(recap_message)
            else:
                # Check for phase transition BEFORE generating follow-up
                phase_transitioned = False
                if await should_transition_to_backlog_phase(
                    state, user_message, call_llm_chat
                ):
                    logger.info(
                        "[OwnerAgent] Transitioning from business_context to backlog_creation | session=%s",
                        state.session_id,
                    )
                    state.current_phase = "backlog_creation"

                    # Generar diagrama funcional al finalizar fase 1
                    try:
                        logger.info(
                            "[OwnerAgent] Generating functional diagram at end of Phase 1 | session=%s",
                            state.session_id,
                        )
                        from .diagram_generator import generate_functional_diagram
                        functional_diagram_mermaid = await generate_functional_diagram(
                            state, project_context
                        )

                        # Persistir el diagrama en el estado
                        if functional_diagram_mermaid:
                            state.functional_diagram = functional_diagram_mermaid
                            logger.info(
                                "[OwnerAgent] Functional diagram generated and persisted | session=%s | length=%d",
                                state.session_id,
                                len(functional_diagram_mermaid),
                            )
                    except Exception as diagram_error:
                        logger.error(
                            "[OwnerAgent] Failed to generate functional diagram during phase transition | session=%s | error=%s",
                            state.session_id,
                            diagram_error,
                            exc_info=True,
                        )
                        # Continuar sin el diagrama si falla

                    # Generate contextualized transition message using LLM
                    try:
                        logger.info(
                            "[OwnerAgent] Generating contextualized phase transition message | session=%s",
                            state.session_id,
                        )

                        # Build context summary for transition message
                        context_summary = []
                        if state.business_objective:
                            context_summary.append(f"Objetivo: {state.business_objective[:150]}...")
                        if state.target_users:
                            context_summary.append(f"Usuarios: {state.target_users[:100]}...")
                        if state.overview:
                            context_summary.append(f"Resumen: {state.overview[:150]}...")

                        context_text = "\n".join(context_summary) if context_summary else "contexto de negocio del proyecto"

                        transition_prompt = f"""Eres el Owner Agent (PM) de un proyecto de software. Has completado la fase de recopilación del contexto de negocio y ahora vas a pasar a la fase de estructuración del backlog.

El contexto de negocio que has recopilado incluye:
{context_text}

Genera un mensaje breve (2-3 oraciones) para comunicarle al usuario que:
1. Has comprendido el contexto de negocio
2. Ahora pasarás a estructurar las funcionalidades en épicas e historias de usuario
3. Mantén un tono profesional pero amigable

Responde ÚNICAMENTE con el mensaje, sin explicaciones adicionales."""

                        transition_messages = [
                            {"role": "system", "content": "Eres un PM profesional y comunicativo."},
                            {"role": "user", "content": transition_prompt}
                        ]

                        transition_message = await call_llm_chat(
                            transition_messages,
                            temperature=0.7,
                            max_tokens=150
                        )

                        if not transition_message or not transition_message.strip():
                            # Fallback si el LLM no responde
                            transition_message = (
                                "Perfecto, ya tengo claro el contexto de negocio. "
                                "Ahora vamos a estructurar las funcionalidades del proyecto en épicas e historias de usuario."
                            )

                        logger.info(
                            "[OwnerAgent] Generated transition message | session=%s | length=%d",
                            state.session_id,
                            len(transition_message),
                        )

                    except Exception as transition_error:
                        logger.error(
                            "[OwnerAgent] Failed to generate transition message, using fallback | session=%s | error=%s",
                            state.session_id,
                            transition_error,
                        )
                        transition_message = (
                            "Perfecto, ya tengo claro el contexto de negocio. "
                            "Ahora vamos a estructurar las funcionalidades del proyecto en épicas e historias de usuario."
                        )

                    append_message(state, "assistant", transition_message)
                    messages.append(transition_message)
                    phase_transitioned = True
                    logger.info(
                        "[OwnerAgent] Phase transition message sent, skipping follow-up generation | session=%s",
                        state.session_id,
                    )

                # Only generate follow-up if we didn't just transition phases
                if not phase_transitioned:
                    logger.info(
                        "[OwnerAgent] Generating follow-up question | session=%s | phase=%s",
                        state.session_id,
                        state.current_phase,
                    )
                    assistant_message = await generate_owner_followup(
                        state, project_context or {}, call_llm_chat
                    )

                    if not assistant_message:
                        assistant_message = "Gracias por la información. ¿Podrías brindarme más detalles para continuar?"

                    append_message(state, "assistant", assistant_message)
                    messages.append(assistant_message)
        except Exception as exc:
            logger.error(
                "Error processing conversation turn | session=%s | %s",
                state.session_id,
                exc,
                exc_info=True,
            )
            error_message = "Tuve un inconveniente preparando la respuesta. ¿Podrías repetir o reformular tu última indicación?"
            append_message(state, "assistant", error_message)
            messages.append(error_message)

    state_dict = state.model_dump(mode="json")
    # IMPORTANT: DO NOT remove conversation from state_dict
    # This preserves conversation history for context persistence across service restarts
    # Previous behavior: state_dict.pop("conversation", None) - REMOVED
    # Conversation is now preserved in orchestrator's session context

    # Incluir diagrama funcional si está disponible
    functional_diagram_to_send = state.functional_diagram if hasattr(state, 'functional_diagram') else None

    logger.debug(
        "[OwnerAgent] Preparing response | session=%s | conversation_messages=%d | state_fields=%s",
        state.session_id,
        len(state.conversation),
        list(state_dict.keys()),
    )

    return ConversationResponse(
        owner_session_id=state.session_id,
        messages=messages,
        handoff_ready=handoff_ready,
        deliverables=deliverables,
        state=state_dict,
        next_agent=next_agent,
        backlog_update=backlog_update_dict,  # Include updated backlog
        functional_diagram=functional_diagram_to_send,  # Include functional diagram
    )
