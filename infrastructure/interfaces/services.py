"""Infrastructure-independent service interfaces for the event mesh."""

from abc import ABC, abstractmethod
from typing import Any, Protocol


class EventBus(ABC):
    @abstractmethod
    def publish_event(self, event: dict[str, Any]) -> None:
        """Accept an event for publication."""


class QueueService(ABC):
    @abstractmethod
    def enqueue_event(self, queue_name: str, event: dict[str, Any]) -> str:
        """Enqueue an event and return its delivery handle."""

    @abstractmethod
    def receive_event(self, queue_name: str) -> dict[str, Any] | None:
        """Receive a message, or return None when the queue is empty."""

    @abstractmethod
    def acknowledge_event(self, queue_name: str, receipt_handle: str) -> None:
        """Acknowledge a received message."""

    @abstractmethod
    def reject_event(self, queue_name: str, receipt_handle: str, reason: str) -> None:
        """Reject a received message with a reason."""


class NotificationService(Protocol):
    def notify(self, recipient: str, message: str) -> None: ...


class EventRepository(Protocol):
    def save(self, event: dict[str, Any]) -> None: ...

    def get(self, event_id: str) -> dict[str, Any] | None: ...


class PermissionService(Protocol):
    def is_allowed(self, actor: str, action: str, resource: str) -> bool: ...
