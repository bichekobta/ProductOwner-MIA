"""Diagram Renderer - Shared rendering library for IA Factory."""

from .mermaid import render_mermaid_to_png
from .exceptions import DiagramRenderError

__version__ = "0.1.0"

__all__ = [
    "render_mermaid_to_png",
    "DiagramRenderError",
]

