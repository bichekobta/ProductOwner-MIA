"""Shared messaging primitives used across services."""

from .bus import Message, MessageBus

__all__ = ["Message", "MessageBus"]
