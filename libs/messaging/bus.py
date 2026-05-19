"""In-memory message bus contracts and placeholders."""

from dataclasses import dataclass, field
from typing import Callable, Dict, List


@dataclass
class Message:
    """Simple message envelope shared across services."""

    type: str
    payload: dict = field(default_factory=dict)


class MessageBus:
    """Publisher/subscriber registry.

    This is a minimal scaffold that should be replaced with a proper
    broker client (Redis, NATS, RabbitMQ, etc.).
    """

    def __init__(self) -> None:
        self._subscribers: Dict[str, List[Callable[[Message], None]]] = {}

    def publish(self, message: Message) -> None:
        """Send a message to all interested subscribers."""
        for callback in self._subscribers.get(message.type, []):
            callback(message)

    def subscribe(self, message_type: str, callback: Callable[[Message], None]) -> None:
        """Register a handler for a given message type."""
        self._subscribers.setdefault(message_type, []).append(callback)
