"""LLM Provider Plugins.

This package contains all LLM provider plugin implementations. Each plugin
automatically registers itself with the global registry when imported.

Available Plugins:
- groq: Groq LLM provider (fast inference)
- deepseek: DeepSeek LLM provider
- gemini: Google Gemini provider
- anthropic: Anthropic Claude provider

Usage:
    # Import all plugins (triggers auto-registration)
    from app.plugins import groq, deepseek, gemini, anthropic

    # Or import specific plugins
    from app.plugins.groq import GroqProvider
"""

# Import all plugins to trigger auto-registration
# Each plugin module registers itself with the global registry on import

from . import anthropic, deepseek, gemini, groq

__all__ = [
    "groq",
    "deepseek",
    "gemini",
    "anthropic",
]
