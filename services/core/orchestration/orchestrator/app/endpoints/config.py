"""
Configuration endpoints - Extracted from main.py.

This maintains EXACT same behavior as original endpoints.
NO functionality changes - just reorganization into separate module.

Original location: main.py lines 167-209
Week 1 Day 2: Step 2.3 - Extract Config endpoints
"""

from __future__ import annotations

import logging
from typing import Any, Dict

from fastapi import APIRouter, Depends, HTTPException

from ..config_manager import ConfigurationManager
from ..dependencies import get_config_manager

# Module logger
logger = logging.getLogger(__name__)

# Create router for configuration endpoints
router = APIRouter(prefix="/v1/config", tags=["configuration"])


@router.get("")
async def list_all_configurations(
    config_manager: ConfigurationManager = Depends(get_config_manager),
) -> Dict[str, Any]:
    """
    List all agent configurations.

    This is EXACT replica of original main.py lines 168-174.
    NO logic changes - just moved to separate module.

    Args:
        config_manager: Injected configuration manager

    Returns:
        Dictionary with all agent configurations

    Raises:
        HTTPException: If listing configurations fails
    """
    try:
        return config_manager.list_all_configs()
    except Exception as e:
        logger.error(f"Error listing configurations: {str(e)}")
        raise HTTPException(
            status_code=500, detail=f"List configurations failed: {str(e)}"
        )


@router.get("/{agent}")
async def get_agent_configuration(
    agent: str,
    config_manager: ConfigurationManager = Depends(get_config_manager),
) -> Dict[str, Any]:
    """
    Get configuration for specific agent.

    This is EXACT replica of original main.py lines 177-187.
    NO logic changes - just moved to separate module.

    Args:
        agent: Agent name (owner, architect, developer)
        config_manager: Injected configuration manager

    Returns:
        Dictionary with agent configuration

    Raises:
        HTTPException: If agent configuration not found
    """
    try:
        config = config_manager.get_agent_config(agent)
        return config
    except Exception as e:
        logger.error(f"Error getting config for {agent}: {str(e)}")
        raise HTTPException(
            status_code=404, detail=f"Agent '{agent}' configuration not found"
        )


@router.get("/files")
async def list_configuration_files(
    config_manager: ConfigurationManager = Depends(get_config_manager),
) -> Dict[str, Any]:
    """
    List available configuration files.

    This is EXACT replica of original main.py lines 190-198.
    NO logic changes - just moved to separate module.

    Args:
        config_manager: Injected configuration manager

    Returns:
        Dictionary with list of configuration files

    Raises:
        HTTPException: If listing files fails
    """
    try:
        files = config_manager.list_config_files()
        return {"files": files}
    except Exception as e:
        logger.error(f"Error listing config files: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Operation failed: {str(e)}")


@router.post("/reload")
async def reload_configuration(
    config_manager: ConfigurationManager = Depends(get_config_manager),
) -> Dict[str, Any]:
    """
    Reload configuration from disk.

    This is EXACT replica of original main.py lines 201-209.
    NO logic changes - just moved to separate module.

    Args:
        config_manager: Injected configuration manager

    Returns:
        Dictionary with reload status

    Raises:
        HTTPException: If reload fails
    """
    try:
        success = config_manager.reload_config()
        return {"reloaded": success}
    except Exception as e:
        logger.error(f"Error reloading configuration: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Operation failed: {str(e)}")
