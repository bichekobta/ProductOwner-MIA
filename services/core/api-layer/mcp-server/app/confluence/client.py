"""Confluence client using Atlassian Python API.

This module provides an async wrapper around the atlassian-python-api library
for Confluence operations. It handles authentication, API calls, and error handling.
"""

import logging
from typing import Any, Dict, List, Optional

from atlassian import Confluence
from markdownify import markdownify as md

from ..config import settings
from ..exceptions import (
    ConfluenceAuthenticationError,
    ConfluenceError,
    ConfluenceNotFoundError,
)

logger = logging.getLogger("mcp-atlassian.confluence.client")


class ConfluenceClient:
    """Async wrapper for Atlassian Confluence API.

    This client handles:
    - Authentication (API token, Personal Access Token, OAuth)
    - Page operations (create, read, update, delete)
    - Search operations (CQL)
    - Space operations
    - Error handling and logging
    """

    def __init__(
        self,
        url: Optional[str] = None,
        auth: Optional[tuple[str, str] | str] = None,
        vault_credentials = None
    ):
        """Initialize Confluence client with configuration.

        Priority:
        1. Vault credentials (if vault_credentials provided)
        2. Explicit url/auth parameters
        3. Settings from environment variables

        Args:
            url: Confluence URL (optional, will use vault or settings)
            auth: Authentication (optional, will use vault or settings)
            vault_credentials: VaultCredentials object from vault_resolver
        """
        # Determine URL and auth based on priority
        if vault_credentials:
            # Use vault credentials
            self.url = vault_credentials.url
            self.auth = vault_credentials.get_auth()
            logger.info(
                f"Confluence client using vault credentials | "
                f"source={vault_credentials.source} | "
                f"credential_id={vault_credentials.credential_id}"
            )
        elif url and auth:
            # Use explicit parameters
            self.url = url
            self.auth = auth
            logger.info("Confluence client using explicit credentials")
        else:
            # Fallback to environment variables (legacy behavior)
            if not settings.is_confluence_configured():
                raise ConfluenceAuthenticationError(
                    "Confluence is not properly configured. Check CONFLUENCE_URL and authentication credentials."
                )
            self.url = settings.confluence_url
            self.auth = settings.get_confluence_auth()
            logger.info("Confluence client using environment variable credentials")

        # Validate we have credentials
        if not self.url or not self.auth:
            raise ConfluenceAuthenticationError(
                "No Confluence credentials available. Configure vault or environment variables."
            )

        # Initialize Atlassian Confluence client
        if isinstance(self.auth, tuple):
            # Basic auth (username, token)
            username, token = self.auth
            self.confluence = Confluence(
                url=self.url,
                username=username,
                password=token,
                cloud=True,
            )
            logger.info(f"Confluence client initialized with basic auth for {username}")
        elif isinstance(self.auth, str):
            # Personal Access Token or Bearer token
            if self.auth.startswith("Bearer "):
                # OAuth token
                token = self.auth.replace("Bearer ", "")
                self.confluence = Confluence(url=self.url, token=token, cloud=True)
                logger.info("Confluence client initialized with OAuth token")
            else:
                # Personal Access Token
                self.confluence = Confluence(url=self.url, token=self.auth, cloud=False)
                logger.info(
                    "Confluence client initialized with Personal Access Token"
                )
        else:
            raise ConfluenceAuthenticationError(
                "Invalid Confluence authentication configuration"
            )

    def _convert_markdown_to_storage(self, markdown_text: str) -> str:
        """Convert Markdown to Confluence storage format (HTML).

        Args:
            markdown_text: Markdown text

        Returns:
            HTML string for Confluence storage format
        """
        # Simple conversion - Confluence accepts HTML
        # For more complex formatting, could use markdown library
        import markdown

        html = markdown.markdown(markdown_text)
        return html

    def _convert_storage_to_markdown(self, html: str) -> str:
        """Convert Confluence storage format (HTML) to Markdown.

        Args:
            html: HTML string from Confluence

        Returns:
            Markdown text
        """
        return md(html)

    async def create_page(
        self,
        space_key: str,
        title: str,
        content: str,
        parent_id: Optional[str] = None,
        content_format: str = "markdown",
    ) -> Dict[str, Any]:
        """Create a page in Confluence.

        Args:
            space_key: Confluence space key (e.g., "MFS")
            title: Page title
            content: Page content (markdown or HTML)
            parent_id: Parent page ID (optional)
            content_format: Content format ("markdown" or "html")

        Returns:
            Dictionary with created page details:
            {
                "id": "123456",
                "title": "Page title",
                "url": "https://...",
                "space_key": "MFS"
            }

        Raises:
            ConfluenceError: If page creation fails
        """
        try:
            logger.info(f"Creating page in space {space_key}: {title}")

            # Convert content if needed
            if content_format == "markdown":
                html_content = self._convert_markdown_to_storage(content)
            else:
                html_content = content

            # Create page
            result = self.confluence.create_page(
                space=space_key,
                title=title,
                body=html_content,
                parent_id=parent_id,
            )

            page_id = result.get("id")
            page_url = f"{self.url}/pages/viewpage.action?pageId={page_id}"

            logger.info(f"✅ Page created: {page_id}")

            return {
                "id": page_id,
                "title": result.get("title"),
                "url": page_url,
                "space_key": space_key,
            }

        except Exception as e:
            error_msg = str(e)
            logger.error(f"Failed to create page: {error_msg}")
            
            # Provide more helpful error messages for common permission issues
            if "permission" in error_msg.lower() or "does not have permission" in error_msg.lower():
                raise ConfluenceError(
                    f"Permission denied: The user does not have permission to create pages in space '{space_key}'. "
                    f"Please ensure the user has 'Add' or 'Admin' permissions in the space. "
                    f"Original error: {error_msg}"
                )
            elif "not found" in error_msg.lower() or "does not exist" in error_msg.lower():
                raise ConfluenceError(
                    f"Space '{space_key}' not found or does not exist. "
                    f"Please verify the space key is correct. Original error: {error_msg}"
                )
            else:
                raise ConfluenceError(f"Failed to create page: {error_msg}")

    async def get_page(
        self, page_id: str, include_content: bool = True
    ) -> Dict[str, Any]:
        """Get a Confluence page by ID.

        Args:
            page_id: Page ID
            include_content: Whether to include page content (default: True)

        Returns:
            Dictionary with page details:
            {
                "id": "123456",
                "title": "Page title",
                "content": "Page content (markdown)",
                "url": "https://...",
                "space_key": "MFS",
                "version": 1
            }

        Raises:
            ConfluenceNotFoundError: If page not found
            ConfluenceError: If retrieval fails
        """
        try:
            logger.info(f"Getting page: {page_id}")

            # Get page
            expand = "body.storage,space,version" if include_content else "space,version"
            page = self.confluence.get_page_by_id(page_id, expand=expand)

            if not page:
                raise ConfluenceNotFoundError(f"Page {page_id} not found")

            result = {
                "id": page.get("id"),
                "title": page.get("title"),
                "url": f"{self.url}{page.get('_links', {}).get('webui', '')}",
                "space_key": page.get("space", {}).get("key"),
                "version": page.get("version", {}).get("number"),
            }

            # Add content if requested
            if include_content:
                body = page.get("body", {}).get("storage", {})
                html_content = body.get("value", "")
                # Convert to markdown
                result["content"] = self._convert_storage_to_markdown(html_content)
                result["content_html"] = html_content

            logger.info(f"✅ Page retrieved: {page_id}")
            return result

        except ConfluenceNotFoundError:
            raise
        except Exception as e:
            logger.error(f"Failed to get page: {str(e)}")
            raise ConfluenceError(f"Failed to get page: {str(e)}")

    async def search_pages(
        self,
        query: str,
        space_key: Optional[str] = None,
        max_results: int = 25,
    ) -> Dict[str, Any]:
        """Search Confluence pages using CQL.

        Args:
            query: Search query (CQL or text)
            space_key: Filter by space key (optional)
            max_results: Maximum results to return (default: 25, max: 100)

        Returns:
            Dictionary with search results:
            {
                "total": 10,
                "pages": [
                    {
                        "id": "123456",
                        "title": "Page title",
                        "url": "https://...",
                        "space_key": "MFS",
                        "excerpt": "Page excerpt..."
                    }
                ]
            }

        Raises:
            ConfluenceError: If search fails
        """
        try:
            logger.info(f"Searching Confluence: {query}")

            # Build CQL query
            cql = f'text ~ "{query}"'
            if space_key:
                cql += f" and space = {space_key}"

            # Limit max_results
            if max_results > 100:
                logger.warning(f"max_results {max_results} exceeds limit, capping at 100")
                max_results = 100

            # Execute search
            results = self.confluence.cql(cql, limit=max_results)

            pages = []
            for result in results.get("results", []):
                content = result.get("content", {})
                excerpt = result.get("excerpt", "")

                pages.append(
                    {
                        "id": content.get("id"),
                        "title": content.get("title"),
                        "type": content.get("type"),
                        "url": f"{self.url}{content.get('_links', {}).get('webui', '')}",
                        "space_key": content.get("space", {}).get("key"),
                        "excerpt": excerpt,
                    }
                )

            logger.info(f"✅ Found {len(pages)} pages")

            return {"total": len(pages), "pages": pages, "query": query}

        except Exception as e:
            logger.error(f"Failed to search pages: {str(e)}")
            raise ConfluenceError(f"Failed to search pages: {str(e)}")

    async def update_page(
        self,
        page_id: str,
        title: Optional[str] = None,
        content: Optional[str] = None,
        content_format: str = "markdown",
    ) -> Dict[str, Any]:
        """Update a Confluence page.

        Args:
            page_id: Page ID to update
            title: New title (optional)
            content: New content (optional)
            content_format: Content format ("markdown" or "html")

        Returns:
            Dictionary with updated page details

        Raises:
            ConfluenceError: If update fails
        """
        try:
            logger.info(f"Updating page: {page_id}")

            # Get current page
            page = self.confluence.get_page_by_id(page_id, expand="body.storage,version")

            if not page:
                raise ConfluenceNotFoundError(f"Page {page_id} not found")

            # Prepare update
            new_title = title if title else page.get("title")
            current_version = page.get("version", {}).get("number", 1)

            # Convert content if provided
            if content:
                if content_format == "markdown":
                    html_content = self._convert_markdown_to_storage(content)
                else:
                    html_content = content
            else:
                # Keep existing content
                html_content = page.get("body", {}).get("storage", {}).get("value", "")

            # Update page
            result = self.confluence.update_page(
                page_id=page_id,
                title=new_title,
                body=html_content,
                parent_id=None,
                type="page",
                representation="storage",
                minor_edit=False,
            )

            logger.info(f"✅ Page updated: {page_id}")

            return {
                "id": result.get("id"),
                "title": result.get("title"),
                "url": f"{self.url}{result.get('_links', {}).get('webui', '')}",
                "version": result.get("version", {}).get("number"),
            }

        except ConfluenceNotFoundError:
            raise
        except Exception as e:
            logger.error(f"Failed to update page: {str(e)}")
            raise ConfluenceError(f"Failed to update page: {str(e)}")

    async def get_spaces(self) -> List[Dict[str, Any]]:
        """Get list of accessible Confluence spaces.

        Returns:
            List of spaces

        Raises:
            ConfluenceError: If retrieval fails
        """
        try:
            logger.info("Getting Confluence spaces")

            spaces = self.confluence.get_all_spaces(start=0, limit=100)

            result = []
            for space in spaces.get("results", []):
                result.append(
                    {
                        "key": space.get("key"),
                        "id": space.get("id"),
                        "name": space.get("name"),
                        "type": space.get("type"),
                    }
                )

            logger.info(f"✅ Found {len(result)} spaces")
            return result

        except Exception as e:
            logger.error(f"Failed to get spaces: {str(e)}")
            raise ConfluenceError(f"Failed to get spaces: {str(e)}")

    async def get_space_by_key(self, space_key: str) -> Optional[Dict[str, Any]]:
        """Get a Confluence space by its key.

        Args:
            space_key: Space key (e.g., "TEAM")

        Returns:
            Space dictionary with key, name, id, etc. or None if not found
        """
        try:
            space_key_upper = space_key.strip().upper()
            spaces = await self.get_spaces()
            return next(
                (s for s in spaces if s.get("key", "").upper() == space_key_upper),
                None
            )
        except Exception as e:
            logger.warning(f"Could not get space by key: {str(e)}")
            return None

    async def space_exists(self, space_key: str) -> bool:
        """Check if a Confluence space exists.

        Args:
            space_key: Space key to check (e.g., "TEAM")

        Returns:
            True if space exists, False otherwise
        """
        try:
            space_key_upper = space_key.strip().upper()
            logger.debug(f"Checking if Confluence space exists: {space_key_upper}")
            
            # Try to get the space
            space = self.confluence.get_space(space_key_upper)
            
            if space:
                logger.debug(f"✅ Confluence space exists: {space_key_upper}")
                return True
            else:
                logger.debug(f"❌ Confluence space does not exist: {space_key_upper}")
                return False
                
        except Exception as e:
            error_msg = str(e).lower()
            # If space not found, it doesn't exist
            if "not found" in error_msg or "does not exist" in error_msg or "404" in error_msg:
                logger.debug(f"❌ Confluence space does not exist: {space_key.strip().upper()}")
                return False
            # For other errors, log and return False
            logger.warning(f"Error checking if space exists: {str(e)}")
            return False

    async def can_create_pages(self, space_key: str) -> tuple[bool, Optional[str]]:
        """Check if the current user can create pages in a Confluence space.

        This method attempts to verify permissions by trying to access the space
        and checking if the user has write permissions.

        Args:
            space_key: Space key to check (e.g., "TEAM")

        Returns:
            Tuple of (can_create: bool, error_message: Optional[str])
            - can_create: True if user can create pages, False otherwise
            - error_message: Error message if permission check failed, None if successful
        """
        try:
            space_key_upper = space_key.strip().upper()
            logger.debug(f"Checking if user can create pages in space: {space_key_upper}")
            
            # Try to get the space with expand parameters to check access
            try:
                space = self.confluence.get_space(space_key_upper, expand="permissions")
                
                if not space:
                    return False, f"Space '{space_key_upper}' not found"
                
                # If we can get the space, try to get current user info
                try:
                    current_user = self.confluence.myself()
                    user_key = current_user.get("userKey") or current_user.get("accountId")
                    logger.debug(f"Current user: {user_key}")
                except Exception as e:
                    logger.warning(f"Could not get current user info: {str(e)}")
                    # Continue anyway - we'll test by trying to create a page
                
                # The best way to verify permissions is to try creating a minimal test page
                # But that would create a page, so instead we check if we can access the space
                # and if the space exists, we assume we can create pages if we're the creator
                # or if we have access to the space
                
                # For now, if we can get the space, we'll assume we can create pages
                # The actual permission check will happen when we try to create the page
                logger.debug(f"✅ Space accessible, assuming user can create pages")
                return True, None
                
            except Exception as e:
                error_msg = str(e)
                error_lower = error_msg.lower()
                
                # Check for permission errors
                if "permission" in error_lower or "does not have permission" in error_lower:
                    return False, f"User does not have permission to access space '{space_key_upper}': {error_msg}"
                elif "not found" in error_lower or "404" in error_lower:
                    return False, f"Space '{space_key_upper}' not found"
                else:
                    # For other errors, log but don't fail - let the actual page creation handle it
                    logger.warning(f"Could not verify permissions for space '{space_key_upper}': {error_msg}")
                    return True, None  # Assume we can, let the actual creation fail if not
                    
        except Exception as e:
            logger.warning(f"Error checking page creation permissions: {str(e)}")
            # Don't fail the check, let the actual page creation handle errors
            return True, None

    async def find_unique_space_key(
        self, base_key: str, space_name: str, max_attempts: int = 10
    ) -> str:
        """Find a unique space key, appending a number if the base key is taken.

        If a space with the base key exists but has a different name,
        this will generate a unique key by appending numbers (e.g., PFV1, PFV2, etc.)
        
        If the base_key is a GUID (10 alphanumeric chars), it's assumed to be unique
        and no verification is performed (UUID4 collision probability is negligible).

        Args:
            base_key: Base space key (e.g., "PFV" or GUID like "A1B2C3D4E5")
            space_name: Space name to check against existing space
            max_attempts: Maximum number of attempts to find unique key

        Returns:
            Unique space key
        """
        base_key_upper = base_key.strip().upper()
        
        # 🚀 OPTIMIZATION: If key is a GUID (10 alphanumeric chars), assume it's unique
        # UUID4 collision probability is ~0 (36^10 = 3.6 × 10^15 combinations)
        # Pattern: exactly 10 chars, all alphanumeric uppercase
        import re
        is_guid = len(base_key_upper) == 10 and re.match(r'^[A-Z0-9]{10}$', base_key_upper)
        
        if is_guid:
            logger.info(
                f"🔑 GUID detected for space key '{base_key_upper}' - skipping uniqueness check "
                f"(collision probability is negligible)"
            )
            return base_key_upper
        
        # Check if base key exists (only for non-GUID keys)
        existing_space = await self.get_space_by_key(base_key_upper)
        
        if not existing_space:
            # Base key is available
            return base_key_upper
        
        # Check if existing space has the same name
        existing_name = existing_space.get("name", "")
        if existing_name.strip() == space_name.strip():
            # Same name and key - it's the same space
            logger.info(f"Space with key '{base_key_upper}' and name '{space_name}' already exists")
            return base_key_upper
        
        # Different name - need to generate unique key
        logger.info(
            f"Space key '{base_key_upper}' exists but with different name "
            f"('{existing_name}' vs '{space_name}'). Generating unique key..."
        )
        
        # Try to extract version number from space name (e.g., "v9" from "prueba-fabio v9")
        import re
        version_match = re.search(r'\bv?(\d+)\b', space_name, re.IGNORECASE)
        if version_match:
            version = version_match.group(1)
            # Try using version in key (e.g., PFV9)
            candidate_key = f"{base_key_upper}{version}"
            if not await self.space_exists(candidate_key):
                logger.info(f"Generated unique space key with version: {candidate_key}")
                return candidate_key
        
        # Fallback: try sequential numbers
        for i in range(1, max_attempts + 1):
            candidate_key = f"{base_key_upper}{i}"
            if not await self.space_exists(candidate_key):
                logger.info(f"Generated unique space key: {candidate_key}")
                return candidate_key
        
        # If all attempts failed, raise error
        raise ConfluenceError(
            f"Could not generate unique space key after {max_attempts} attempts. "
            f"Base key: {base_key_upper}"
        )


# Singleton instance
_confluence_client: Optional[ConfluenceClient] = None


def get_confluence_client() -> ConfluenceClient:
    """Get or create Confluence client singleton.

    Returns:
        ConfluenceClient instance

    Raises:
        ConfluenceAuthenticationError: If Confluence is not configured
    """
    global _confluence_client

    if _confluence_client is None:
        _confluence_client = ConfluenceClient()

    return _confluence_client


async def get_confluence_client_async(
    project_id: Optional[str] = None,
    user_id: Optional[str] = None,
    use_vault: bool = True
) -> ConfluenceClient:
    """Get or create Confluence client with vault credentials support (async version).

    This is the preferred method to call from async contexts as it properly
    handles async vault credential resolution.

    Args:
        project_id: Project ID for vault credential resolution
        user_id: User ID for vault credential resolution
        use_vault: Whether to use vault credentials (default: True)

    Returns:
        ConfluenceClient instance

    Raises:
        ConfluenceAuthenticationError: If Confluence is not configured
    """
    global _confluence_client

    # If vault is disabled or not requested, use singleton with env vars
    if not use_vault or not settings.vault_enabled:
        if _confluence_client is None:
            _confluence_client = ConfluenceClient()
        return _confluence_client

    # Try to resolve vault credentials
    try:
        from ..vault_resolver import resolve_confluence_credentials

        vault_credentials = await resolve_confluence_credentials(
            project_id=project_id, user_id=user_id
        )

        if vault_credentials:
            # Create new client with vault credentials
            # Don't cache it as it's project/user-specific
            return ConfluenceClient(vault_credentials=vault_credentials)
        else:
            # No vault credentials found, fallback to env vars
            logger.warning(
                f"No vault credentials found for project_id={project_id}, "
                f"user_id={user_id}, falling back to environment variables"
            )
            if _confluence_client is None:
                _confluence_client = ConfluenceClient()
            return _confluence_client

    except Exception as e:
        logger.error(
            f"Error resolving vault credentials: {e}, "
            f"falling back to environment variables",
            exc_info=True
        )
        # Fallback to singleton with env vars
        if _confluence_client is None:
            _confluence_client = ConfluenceClient()
        return _confluence_client