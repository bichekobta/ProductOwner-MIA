"""
GitHub MCP Plugin

This plugin connects to the GitHub MCP Server via the mcp-proxy service.
It provides access to GitHub tools for managing repositories, issues, PRs, etc.
"""

import asyncio
import logging
import os
import time
from typing import Any, Dict, List, Optional, Tuple

from ...core.plugin_base import ExternalMCPPlugin, ToolMetadata
from ...config import settings
from ...vault_resolver import resolve_github_credentials

logger = logging.getLogger(__name__)


class GitHubPlugin(ExternalMCPPlugin):
    """Plugin that connects to GitHub MCP Server via mcp-proxy"""
    
    def __init__(self):
        # Get MCP proxy URL from settings
        # Try direct connection first, fallback to Kong if needed
        mcp_url = getattr(settings, 'github_mcp_url', 'http://mcp-proxy:8002')
        # If URL is through Kong, try direct connection first
        if 'kong' in mcp_url:
            # Try direct connection to mcp-proxy
            direct_url = 'http://mcp-proxy:8002'
            logger.debug(f"GitHubPlugin: Kong URL detected, will try direct: {direct_url}")
            mcp_url = direct_url
        super().__init__(mcp_url)
        logger.debug(f"GitHubPlugin initialized with URL: {mcp_url}")
        self._credential_cache: Dict[
            Tuple[Optional[str], Optional[str]], Tuple[float, Any]
        ] = {}
        self._credential_cache_ttl = 300.0
    
    @property
    def name(self) -> str:
        return "github"
    
    def is_configured(self) -> bool:
        """
        Verifica si GitHub está configurado.
        
        Returns:
            bool: True si GITHUB_TOKEN está configurado o vault está habilitado
        """
        github_token = getattr(settings, 'github_token', None)
        vault_enabled = getattr(settings, 'vault_enabled', False)
        is_configured = (github_token is not None and github_token != "") or vault_enabled
        
        if not is_configured:
            logger.debug("GitHub plugin not configured (missing GITHUB_TOKEN and vault disabled)")
        
        return is_configured
    
    async def on_startup(self) -> None:
        """Inicializa conexión con GitHub MCP via proxy"""
        if not self.is_configured():
            logger.warning("⚠️ GitHub plugin not configured (missing GITHUB_TOKEN)")
            return
        
        logger.info(f"🚀 Starting GitHub plugin via proxy: {self.mcp_url}")
        
        # ✅ Mejorado: Esperar a que mcp-proxy esté listo (máx 30 segundos)
        import asyncio
        max_retries = 6
        retry_delay = 5  # segundos
        
        for attempt in range(max_retries):
            try:
                # Call parent startup (handles connection and tool discovery)
                await super().on_startup()
                
                if len(self._tools) > 0:
                    logger.info(f"✅ GitHub plugin ready with {len(self._tools)} tools")
                    return
                else:
                    logger.warning(f"⚠️ No tools available yet (attempt {attempt + 1}/{max_retries})")
                    
                    if attempt < max_retries - 1:
                        logger.info(f"⏳ Waiting {retry_delay}s before retry...")
                        await asyncio.sleep(retry_delay)
                        continue
            except Exception as e:
                logger.error(f"❌ Startup attempt {attempt + 1}/{max_retries} failed: {e}")
                
                if attempt < max_retries - 1:
                    logger.info(f"⏳ Waiting {retry_delay}s before retry...")
                    await asyncio.sleep(retry_delay)
                    continue
        
        logger.error(f"❌ Failed to start GitHub plugin after {max_retries} attempts")
    
    async def on_shutdown(self) -> None:
        """Cierra conexión con GitHub MCP"""
        logger.info("🛑 Shutting down GitHub plugin")
        await super().on_shutdown()
    
    def _convert_tools(self, external_tools: List[Dict[str, Any]]) -> List[ToolMetadata]:
        """Convert external tool definitions to ToolMetadata format with vault credential resolution.
        
        Overrides parent method to add vault credential resolution before calling tools.
        ONLY uses vault credentials - no fallback to .env.
        """
        tools = []
        
        for tool_data in external_tools:
            tool_name = tool_data.get("name", "")
            
            if not tool_name:
                logger.warning(f"⚠️ Skipping tool with empty name from {self.mcp_url}")
                continue
            
            # Create a proxy handler for this tool with vault credential resolution
            def make_handler(captured_tool_name: str):
                async def handler(**kwargs) -> Dict[str, Any]:
                    """Proxy handler that resolves vault credentials and forwards call to external MCP server.
                    
                    ONLY uses vault credentials - no fallback to .env.
                    """
                    try:
                        # Extract project_id and user_id from arguments for vault resolution
                        project_id = kwargs.pop("project_id", None)
                        user_id = kwargs.pop("user_id", None)
                        
                        # Resolve GitHub credentials from vault - REQUIRED
                        if not settings.vault_enabled:
                            error_msg = "Vault is disabled. GitHub credentials must be configured in vault."
                            logger.error(f"❌ {error_msg}")
                            raise RuntimeError(error_msg)

                        cache_key = (project_id, user_id)
                        now = time.monotonic()
                        cached = self._credential_cache.get(cache_key)
                        credentials = None
                        if cached and (now - cached[0]) < self._credential_cache_ttl:
                            credentials = cached[1]
                            logger.info(
                                "🔐 Using cached GitHub credentials | "
                                f"project_id={project_id} | user_id={user_id}"
                            )
                        else:
                            # NOTE: Resolver tries: project-specific → user-specific → global
                            logger.info(
                                f"🔐 Resolving GitHub credentials from vault | "
                                f"project_id={project_id} | user_id={user_id}"
                            )
                            last_error: Optional[Exception] = None
                            for attempt in range(3):
                                try:
                                    credentials = await resolve_github_credentials(
                                        project_id=project_id,
                                        user_id=user_id
                                    )
                                    if credentials:
                                        self._credential_cache[cache_key] = (now, credentials)
                                    break
                                except Exception as exc:
                                    last_error = exc
                                    if attempt < 2:
                                        await asyncio.sleep(0.5 * (attempt + 1))
                            if not credentials and last_error:
                                raise last_error
                        
                        if not credentials:
                            error_msg = (
                                f"No GitHub credentials found in vault for "
                                f"project_id={project_id} | user_id={user_id}. "
                                f"Please configure GitHub credentials in the integrations module."
                            )
                            logger.error(f"❌ {error_msg}")
                            raise RuntimeError(error_msg)
                        
                        # Get token from vault credentials
                        vault_token = credentials.personal_token or credentials.api_token
                        if not vault_token:
                            error_msg = (
                                f"GitHub credentials found in vault but no token available. "
                                f"credential_id={credentials.credential_id}"
                            )
                            logger.error(f"❌ {error_msg}")
                            raise RuntimeError(error_msg)
                        
                        logger.info(
                            f"✅ Using GitHub credentials from vault | "
                            f"source={credentials.source} | credential_id={credentials.credential_id}"
                        )
                        
                        # Set GITHUB_TOKEN from vault credentials (temporarily)
                        original_token = os.environ.get("GITHUB_TOKEN")
                        os.environ["GITHUB_TOKEN"] = vault_token
                        
                        try:
                            # Call tool with remaining arguments (project_id and user_id removed)
                            result = await self.client.call_tool(captured_tool_name, kwargs)
                            return result
                        finally:
                            # Restore original token if it existed
                            if original_token:
                                os.environ["GITHUB_TOKEN"] = original_token
                            elif "GITHUB_TOKEN" in os.environ:
                                del os.environ["GITHUB_TOKEN"]
                    except Exception as e:
                        logger.error(
                            f"❌ Error executing external tool '{captured_tool_name}': {e}"
                        )
                        raise
                return handler
            
            # Create the handler for this specific tool
            tool_handler = make_handler(tool_name)
            
            # Create ToolMetadata
            try:
                tool_metadata = ToolMetadata(
                    name=tool_name,
                    description=tool_data.get("description", ""),
                    parameters=tool_data.get("parameters", []),
                    handler=tool_handler
                )
                tools.append(tool_metadata)
                logger.debug(f"✅ Converted external tool with vault-only support: {tool_name}")
            except Exception as e:
                logger.warning(
                    f"⚠️ Failed to convert tool '{tool_name}' from {self.mcp_url}: {e}"
                )
                continue
        
        return tools


__all__ = ["GitHubPlugin"]
