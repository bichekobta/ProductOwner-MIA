"""Configuration Manager - consolidated from configuration-manager and configuration-service."""

from __future__ import annotations

import json
import logging
import os
from pathlib import Path
from typing import Any, Dict, List, Optional

logger = logging.getLogger(__name__)


class ConfigurationManager:
    """Consolidated configuration manager for agent settings."""

    def __init__(self, config_root: str = "config", default_config_file: str = "agents.json"):
        """Initialize configuration manager."""
        self.config_root = Path(config_root)
        self.default_config_file = default_config_file
        self.config_path = self.config_root / default_config_file

        # Fallback configuration if files are missing
        self.fallback_config = {
            "architect": {
                "model": "deepseek-chat",
                "fallback": ["deepseek-reasoner", "deepseek-coder"],
                "temperature": 0.2,
                "max_tokens": 6000
            },
            "owner": {
                "model": "deepseek-chat",
                "fallback": ["deepseek-reasoner", "deepseek-coder"],
                "temperature": 0.3,
                "max_tokens": 6000
            },
            "developer": {
                "model": "deepseek-coder",
                "fallback": ["deepseek-chat", "deepseek-reasoner"],
                "temperature": 0.15,
                "max_tokens": 1200
            },
        }

        # Cache for loaded configuration
        self._config_cache: Optional[Dict[str, Any]] = None
        self._last_modified: Optional[float] = None

    def _load_configuration(self) -> Dict[str, Any]:
        """Load configuration from disk with caching."""
        try:
            if self.config_path.exists():
                current_modified = self.config_path.stat().st_mtime

                # Check if we need to reload
                if self._config_cache is None or self._last_modified != current_modified:
                    logger.info(f"Loading configuration from {self.config_path}")
                    config_content = self.config_path.read_text()
                    self._config_cache = json.loads(config_content)
                    self._last_modified = current_modified

                return self._config_cache
            else:
                logger.warning(f"Configuration file not found: {self.config_path}, using fallback")
                return self.fallback_config

        except Exception as e:
            logger.error(f"Error loading configuration: {str(e)}, using fallback")
            return self.fallback_config

    def get_agent_config(self, agent: str) -> Dict[str, Any]:
        """Get configuration for a specific agent."""
        config = self._load_configuration()

        if agent not in config:
            logger.warning(f"Agent '{agent}' not found in configuration, using fallback")
            return self.fallback_config.get(agent, {})

        return config[agent]

    def list_all_configs(self) -> Dict[str, Any]:
        """Return all agent configurations."""
        return self._load_configuration()

    def list_config_files(self) -> List[str]:
        """List all configuration files in config directory."""
        try:
            if not self.config_root.exists():
                logger.warning(f"Configuration directory does not exist: {self.config_root}")
                return []

            files = [p.name for p in self.config_root.glob("*.json")]
            return files
        except Exception as e:
            logger.error(f"Error listing configuration files: {str(e)}")
            return []

    def read_config_file(self, file_name: str) -> str:
        """Read specific configuration file."""
        file_path = self.config_root / file_name

        if not file_path.exists():
            raise FileNotFoundError(f"Configuration file '{file_name}' not found")

        try:
            return file_path.read_text()
        except Exception as e:
            logger.error(f"Error reading config file {file_name}: {str(e)}")
            raise

    def get_default_config(self) -> str:
        """Get the default configuration file content."""
        return self.read_config_file(self.default_config_file)

    def get_health_status(self) -> Dict[str, Any]:
        """Return health status of configuration manager."""
        try:
            config = self._load_configuration()
            config_files = self.list_config_files()

            return {
                "status": "healthy",
                "config_file": str(self.config_path),
                "config_exists": self.config_path.exists(),
                "agents_configured": list(config.keys()),
                "available_files": config_files,
                "using_fallback": not self.config_path.exists()
            }
        except Exception as e:
            return {
                "status": "degraded",
                "error": str(e),
                "config_file": str(self.config_path)
            }

    def reload_config(self) -> bool:
        """Force reload configuration from disk."""
        try:
            self._config_cache = None
            self._last_modified = None
            self._load_configuration()
            logger.info("Configuration reloaded successfully")
            return True
        except Exception as e:
            logger.error(f"Error reloading configuration: {str(e)}")
            return False
