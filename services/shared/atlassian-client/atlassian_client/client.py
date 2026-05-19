"""Main Atlassian integration orchestrator."""

import logging
from typing import Any, Dict

from .confluence import create_confluence_documentation
from .exceptions import AtlassianIntegrationError
from .jira import create_jira_epics_and_stories, create_jira_from_structured_backlog

logger = logging.getLogger(__name__)


async def create_atlassian_artifacts(
    mcp_hub_url: str,
    project_key: str,
    space_key: str,
    deliverables: Dict[str, Any],
    session_id: str,
    project_name: str,
    create_confluence: bool = False,
    create_jira: bool = True,
    vault_project_id: str | None = None,
    vault_user_id: str | None = None,
    markdown_content: str | None = None,
) -> Dict[str, Any]:
    """
    Create Confluence documentation and/or Jira epics with stories.
    
    This is the main entry point that orchestrates both integrations.
    It's designed to be resilient: if one integration fails, the other
    can still succeed.
    
    Args:
        mcp_hub_url: URL of MCP Hub service
        project_key: Jira project key (e.g., "PROJ")
        space_key: Confluence space key (e.g., "PROJ")
        deliverables: Agent deliverables with requirements_doc
        session_id: Session UUID
        project_name: Human-readable project name
        create_confluence: Whether to create Confluence docs (default: False, only Architect)
        create_jira: Whether to create Jira issues (default: True, only Owner)
    
    Returns:
        {
            "confluence": {
                "page_id": "123456",
                "page_url": "https://...",
                "title": "Requisitos - Proyecto XYZ"
            },
            "jira": {
                "epics": [...],
                "total_epics": 3,
                "total_stories": 15
            },
            "success": True,
            "errors": []
        }
    """
    result = {
        "confluence": None,
        "jira": None,
        "success": False,
        "errors": []
    }
    
    logger.info("=" * 60)
    logger.info("🚀 Starting Atlassian integration")
    logger.info("=" * 60)
    
    # INTEGRACIÓN 1: Crear página en Confluence (SOLO si create_confluence=True)
    if create_confluence:
        try:
            confluence_title = f"Requisitos - {project_name}"
            logger.info(f"📄 [1/2] Creating Confluence documentation...")
            
            confluence_data = await create_confluence_documentation(
                mcp_hub_url=mcp_hub_url,
                space_key=space_key,
                title=confluence_title,
                deliverables=deliverables,
                session_id=session_id,
                markdown_content=markdown_content,
            )
            
            result["confluence"] = confluence_data
            logger.info(f"✅ Confluence integration completed")
            
        except AtlassianIntegrationError as e:
            error_msg = f"Confluence: {str(e)}"
            logger.warning(f"⚠️  Confluence creation failed (non-critical): {e}")
            result["errors"].append(error_msg)
        except Exception as e:
            error_msg = f"Confluence: Unexpected error - {str(e)}"
            logger.error(f"❌ Unexpected Confluence error: {e}", exc_info=True)
            result["errors"].append(error_msg)
    else:
        logger.info("📄 Skipping Confluence creation (Owner Agent only creates Jira)")
    
    # INTEGRACIÓN 2: Crear múltiples épicas y historias en Jira (SOLO si create_jira=True)
    if not create_jira:
        logger.info("📋 Skipping Jira creation")
        # Marcar como success si al menos una integración fue exitosa
        result["success"] = result["confluence"] is not None
        return result
    try:
        logger.info(f"📋 [2/2] Creating Jira epics and stories...")

        # Detectar si tenemos backlog estructurado (del Owner Agent nuevo)
        # vs requisitos de texto (del Owner Agent antiguo)
        # Las épicas pueden estar en requirements_doc["epics"] o en user_stories["epics"]
        requirements_doc = deliverables.get("requirements_doc", {})
        user_stories = deliverables.get("user_stories", {})
        has_structured_backlog = bool(
            requirements_doc.get("epics") or user_stories.get("epics")
        )

        if has_structured_backlog:
            logger.info("🆕 Using structured backlog from incremental conversation")
            jira_data = await create_jira_from_structured_backlog(
                mcp_hub_url=mcp_hub_url,
                project_key=project_key,
                project_name=project_name,
                deliverables=deliverables,
                session_id=session_id,
                vault_project_id=vault_project_id,
                vault_user_id=vault_user_id,
            )
        else:
            logger.info("📝 Using traditional requirements-based approach")
            jira_data = await create_jira_epics_and_stories(
                mcp_hub_url=mcp_hub_url,
                project_key=project_key,
                project_name=project_name,
                deliverables=deliverables,
                session_id=session_id,
                vault_project_id=vault_project_id,
                vault_user_id=vault_user_id,
            )

        if jira_data.get("success"):
            result["jira"] = jira_data
            logger.info(f"✅ Jira integration completed")
        else:
            error_msg = jira_data.get("error", "No epics created")
            logger.warning(f"⚠️  {error_msg}")
            result["errors"].append(f"Jira: {error_msg}")
    
    except AtlassianIntegrationError as e:
        error_msg = f"Jira: {str(e)}"
        logger.warning(f"⚠️  Jira creation failed (non-critical): {e}")
        result["errors"].append(error_msg)
    except Exception as e:
        error_msg = f"Jira: Unexpected error - {str(e)}"
        logger.error(f"❌ Unexpected Jira error: {e}", exc_info=True)
        result["errors"].append(error_msg)
    
    # Marcar como exitoso si AL MENOS una integración funcionó
    result["success"] = bool(result["confluence"] or result["jira"])
    
    logger.info("=" * 60)
    logger.info(f"🏁 Atlassian integration finished: {'SUCCESS' if result['success'] else 'FAILED'}")
    if result["confluence"]:
        logger.info(f"  ✓ Confluence: {result['confluence']['page_url']}")
    if result["jira"]:
        jira_data = result["jira"]
        total_epics = jira_data.get("total_epics", 0)
        total_stories = jira_data.get("total_stories", 0)
        logger.info(f"  ✓ Jira: {total_epics} épicas, {total_stories} historias creadas")
        if jira_data.get("epics"):
            for epic in jira_data["epics"]:
                logger.info(f"    • {epic['name']}: {epic['stories_count']} historias ({epic['epic_url']})")
    if result["errors"]:
        logger.info(f"  ⚠ Errors: {len(result['errors'])}")
    logger.info("=" * 60)
    
    return result

