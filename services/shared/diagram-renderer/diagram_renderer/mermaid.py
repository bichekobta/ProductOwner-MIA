"""Mermaid diagram rendering module with triple fallback."""

import base64
import logging
from typing import Optional

import httpx

from .exceptions import DiagramRenderError

logger = logging.getLogger(__name__)


async def render_mermaid_to_png(
    mermaid_code: str,
    timeout: float = 10.0,
) -> Optional[bytes]:
    """
    Render Mermaid diagram code to raster image bytes (PNG or JPEG).
    
    Uses triple fallback strategy:
    1. Try mermaid.ink API (primary) - returns JPEG
    2. Try kroki.io API (backup) - can return PNG
    3. Return None if both fail (fallback to code block)
    
    Args:
        mermaid_code: Mermaid diagram code (e.g., "graph TD\nA-->B")
        timeout: Request timeout in seconds (default: 10.0)
    
    Returns:
        Raster image bytes (PNG or JPEG) if successful, None if all APIs fail
    
    Raises:
        DiagramRenderError: If there's an unexpected error (not API failures)
    """
    if not mermaid_code or not mermaid_code.strip():
        logger.warning("Empty Mermaid code provided, skipping render")
        return None
    
    # Encode Mermaid code to base64 URL-safe
    try:
        encoded = base64.urlsafe_b64encode(mermaid_code.encode("utf-8")).decode("utf-8")
        # Remove padding (mermaid.ink doesn't need it)
        encoded = encoded.rstrip("=")
    except Exception as exc:
        logger.error(f"Failed to encode Mermaid code to base64: {exc}")
        raise DiagramRenderError(f"Failed to encode Mermaid code: {exc}") from exc
    
    # Try mermaid.ink first (primary)
    png_bytes = await _try_mermaid_ink(encoded, timeout)
    if png_bytes:
        logger.info("✅ Successfully rendered Mermaid diagram via mermaid.ink")
        return png_bytes
    
    # Try kroki.io as backup
    logger.warning("mermaid.ink failed, trying kroki.io as fallback...")
    png_bytes = await _try_kroki(encoded, timeout)
    if png_bytes:
        logger.info("✅ Successfully rendered Mermaid diagram via kroki.io")
        return png_bytes
    
    # Both APIs failed
    logger.error("❌ All Mermaid rendering APIs failed (mermaid.ink and kroki.io)")
    return None


async def _try_mermaid_ink(encoded: str, timeout: float) -> Optional[bytes]:
    """
    Try to render Mermaid diagram using mermaid.ink API.
    
    Args:
        encoded: Base64 URL-safe encoded Mermaid code
        timeout: Request timeout
    
    Returns:
        PNG bytes if successful, None if failed
    """
    url = f"https://mermaid.ink/img/{encoded}"
    
    try:
        async with httpx.AsyncClient(timeout=timeout) as client:
            response = await client.get(url)
            
            if response.status_code == 200 and len(response.content) > 0:
                # Validate image format (PNG or JPEG)
                is_png = response.content[:8] == b'\x89PNG\r\n\x1a\n'
                is_jpeg = response.content[:3] == b'\xff\xd8\xff'
                
                if is_png or is_jpeg:
                    format_type = "PNG" if is_png else "JPEG"
                    logger.info(f"mermaid.ink returned valid {format_type} image")
                    return response.content
                else:
                    logger.warning(f"mermaid.ink returned unexpected format (first bytes: {response.content[:8]})")
                    return None
            else:
                logger.warning(
                    f"mermaid.ink returned status {response.status_code} "
                    f"or empty content (size: {len(response.content)})"
                )
                return None
                
    except httpx.TimeoutException:
        logger.warning(f"mermaid.ink request timed out after {timeout}s")
        return None
    except httpx.RequestError as exc:
        logger.warning(f"mermaid.ink request failed: {exc}")
        return None
    except Exception as exc:
        logger.error(f"Unexpected error calling mermaid.ink: {exc}", exc_info=True)
        return None


async def _try_kroki(encoded: str, timeout: float) -> Optional[bytes]:
    """
    Try to render Mermaid diagram using kroki.io API.
    
    Args:
        encoded: Base64 URL-safe encoded Mermaid code
        timeout: Request timeout
    
    Returns:
        PNG bytes if successful, None if failed
    """
    url = f"https://kroki.io/mermaid/png/{encoded}"
    
    try:
        async with httpx.AsyncClient(timeout=timeout) as client:
            response = await client.get(url)
            
            if response.status_code == 200 and len(response.content) > 0:
                # Validate image format (PNG or JPEG)
                is_png = response.content[:8] == b'\x89PNG\r\n\x1a\n'
                is_jpeg = response.content[:3] == b'\xff\xd8\xff'
                is_svg = response.content[:5] == b'<?xml' or response.content[:4] == b'<svg'
                
                if is_png or is_jpeg:
                    format_type = "PNG" if is_png else "JPEG"
                    logger.info(f"kroki.io returned valid {format_type} image")
                    return response.content
                elif is_svg:
                    logger.warning("kroki.io returned SVG format (not supported, need raster image)")
                    return None
                else:
                    logger.warning(f"kroki.io returned unexpected format (first bytes: {response.content[:8]})")
                    return None
            else:
                logger.warning(
                    f"kroki.io returned status {response.status_code} "
                    f"or empty content (size: {len(response.content)})"
                )
                return None
                
    except httpx.TimeoutException:
        logger.warning(f"kroki.io request timed out after {timeout}s")
        return None
    except httpx.RequestError as exc:
        logger.warning(f"kroki.io request failed: {exc}")
        return None
    except Exception as exc:
        logger.error(f"Unexpected error calling kroki.io: {exc}", exc_info=True)
        return None

