"""Atlassian plugin for MCP server.

This plugin provides integration with Atlassian products (Jira and Confluence).
It wraps the existing jira/ and confluence/ modules into the plugin architecture.
"""

import logging
from typing import List

from ...core.plugin_base import MCPPlugin, ToolMetadata
from ...config import settings

# Import existing tool modules (reuse existing code!)
from ...jira import (
    create_epic,
    create_software_project,
    create_task,
    create_subtask,
    search_issues,
    get_issue,
    update_issue,
    add_comment,
    transition_issue,
    batch_create_issues,
    assign_issue,
    link_to_epic,
    get_project_issues,
    delete_project,
    cleanup_recycle_bin,
)

from ...confluence import (
    create_page,
    get_page,
    search_pages,
    update_page,
    get_spaces,
    create_space,
    update_space,
    delete_space,
    add_comment as confluence_add_comment,
)

logger = logging.getLogger(__name__)


class AtlassianPlugin(MCPPlugin):
    """Plugin for Atlassian (Jira + Confluence) integration.
    
    This plugin wraps the existing jira/ and confluence/ tool modules
    into the new plugin architecture without changing their implementation.
    
    Features:
        - Jira: Create/update issues, epics, tasks, subtasks
        - Jira: Search, transition, assign, comment
        - Confluence: Create/update pages and spaces
        - Confluence: Search pages, manage spaces
    
    Configuration:
        Required environment variables:
        - JIRA_URL and JIRA credentials (for Jira tools)
        - CONFLUENCE_URL and CONFLUENCE credentials (for Confluence tools)
        
    Note:
        At least one service (Jira or Confluence) must be configured
        for this plugin to load.
    """
    
    @property
    def name(self) -> str:
        """Return plugin identifier."""
        return "atlassian"
    
    def is_configured(self) -> bool:
        """Check if at least one Atlassian service is configured.
        
        Returns:
            True if Jira OR Confluence is configured
            False if neither is configured
        """
        is_configured = (
            settings.is_jira_configured() or 
            settings.is_confluence_configured()
        )
        
        if not is_configured:
            logger.debug(
                "Atlassian plugin not configured: "
                "Neither Jira nor Confluence credentials found"
            )
        
        return is_configured
    
    def get_tools(self) -> List[ToolMetadata]:
        """Return all Atlassian tools (Jira + Confluence).
        
        Returns:
            List of ToolMetadata for all available tools
            
        Note:
            Tools are only included if their service is configured:
            - Jira tools require JIRA_URL and credentials
            - Confluence tools require CONFLUENCE_URL and credentials
        """
        tools = []
        
        # Add Jira tools if configured
        if settings.is_jira_configured():
            jira_modules = [
                create_epic,
                create_software_project,
                create_task,
                create_subtask,
                search_issues,
                get_issue,
                update_issue,
                add_comment,
                transition_issue,
                batch_create_issues,
                assign_issue,
                link_to_epic,
                get_project_issues,
                delete_project,
                cleanup_recycle_bin,
            ]
            
            for module in jira_modules:
                # Get handler function from module
                # Tool modules export: TOOL_NAME, TOOL_DESCRIPTION, TOOL_PARAMETERS, and handler function
                handler_name = module.TOOL_NAME
                handler_func = getattr(module, handler_name, None)
                
                if handler_func is None:
                    logger.warning(
                        f"Could not find handler for Jira tool: {handler_name}"
                    )
                    continue
                
                tools.append(
                    ToolMetadata(
                        name=module.TOOL_NAME,
                        description=module.TOOL_DESCRIPTION,
                        parameters=module.TOOL_PARAMETERS,
                        handler=handler_func,
                    )
                )
            
            logger.debug(f"Loaded {len(jira_modules)} Jira tools")
        
        # Add Confluence tools if configured
        if settings.is_confluence_configured():
            confluence_modules = [
                create_page,
                get_page,
                search_pages,
                update_page,
                get_spaces,
                create_space,
                update_space,
                delete_space,
                confluence_add_comment,
            ]
            
            for module in confluence_modules:
                # Get handler function from module
                handler_name = module.TOOL_NAME
                handler_func = getattr(module, handler_name, None)
                
                if handler_func is None:
                    logger.warning(
                        f"Could not find handler for Confluence tool: {handler_name}"
                    )
                    continue
                
                tools.append(
                    ToolMetadata(
                        name=module.TOOL_NAME,
                        description=module.TOOL_DESCRIPTION,
                        parameters=module.TOOL_PARAMETERS,
                        handler=handler_func,
                    )
                )
            
            logger.debug(f"Loaded {len(confluence_modules)} Confluence tools")
        
        logger.info(f"Atlassian plugin loaded {len(tools)} tools total")
        return tools
    
    async def on_startup(self) -> None:
        """Initialize Atlassian plugin.
        
        Logs configuration status and available services.
        """
        logger.info("🚀 Atlassian plugin starting...")
        
        if settings.is_jira_configured():
            logger.info(f"   ✅ Jira configured: {settings.jira_url}")
        else:
            logger.info("   ⚠️  Jira not configured")
        
        if settings.is_confluence_configured():
            logger.info(f"   ✅ Confluence configured: {settings.confluence_url}")
        else:
            logger.info("   ⚠️  Confluence not configured")
        
        if settings.read_only:
            logger.warning("   ⚠️  Read-only mode ENABLED")
        
        logger.info("✅ Atlassian plugin ready")
    
    async def on_shutdown(self) -> None:
        """Cleanup Atlassian plugin resources.
        
        Currently no cleanup needed as HTTP clients are request-scoped.
        """
        logger.info("🛑 Atlassian plugin shutting down...")
        logger.info("✅ Atlassian plugin shutdown complete")


# Export plugin class
__all__ = ["AtlassianPlugin"]


