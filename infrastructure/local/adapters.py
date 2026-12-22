"""Minimal local adapters used to wire the Phase 1 application."""

from dataclasses import dataclass, field
from typing import Any
from uuid import uuid4

from infrastructure.interfaces.services import (
    EventBus,
    EventRepository,
    NotificationService,
    PermissionService,
    QueueService,
)


class LocalEventRepository(EventRepository):
    """In-memory foundation adapter; persistent SQLite arrives in Phase 6."""

    def __init__(self) -> None:
        self._events: dict[str, dict[str, Any]] = {}
        self.validation_logs: list[dict[str, Any]] = []

    def save(self, event: dict[str, Any]) -> None:
        event_id = str(event.get("eventId", event.get("event_id", "")))
        if event_id:
            self._events[event_id] = dict(event)

    def get(self, event_id: str) -> dict[str, Any] | None:
        value = self._events.get(event_id)
        return dict(value) if value is not None else None

    def list_events(self) -> list[dict[str, Any]]:
        return [dict(event) for event in self._events.values()]

    def record_validation(self, event_id: str | None, event_type: str | None,
                          schema_version: str | None, status: str, errors: list[str]) -> None:
        self.validation_logs.append({"eventId": event_id, "eventType": event_type,
                                     "schemaVersion": schema_version, "status": status,
                                     "errors": list(errors)})


class LocalQueueManager(QueueService):
    """Credential-free queue placeholder with explicit in-memory semantics."""

    def __init__(self) -> None:
        self._messages: dict[str, list[tuple[str, dict[str, Any]]]] = {}

    def enqueue_event(self, queue_name: str, event: dict[str, Any]) -> str:
        receipt = str(uuid4())
        self._messages.setdefault(queue_name, []).append((receipt, dict(event)))
        return receipt

    def receive_event(self, queue_name: str) -> dict[str, Any] | None:
        messages = self._messages.get(queue_name, [])
        if not messages:
            return None
        receipt, event = messages[0]
        return {"event": dict(event), "receiptHandle": receipt, "attemptCount": 1}

    def acknowledge_event(self, queue_name: str, receipt_handle: str) -> None:
        self._remove(queue_name, receipt_handle)

    def reject_event(self, queue_name: str, receipt_handle: str, reason: str) -> None:
        del reason  # The phase 4 queue implementation will persist the rejection.
        self._remove(queue_name, receipt_handle)

    def _remove(self, queue_name: str, receipt_handle: str) -> None:
        messages = self._messages.get(queue_name, [])
        self._messages[queue_name] = [item for item in messages if item[0] != receipt_handle]


class LocalEventBus(EventBus):
    """Local bus boundary; routing and publication workflow arrive in Phase 3."""

    def __init__(self, repository: LocalEventRepository) -> None:
        self.repository = repository

    def publish_event(self, event: dict[str, Any]) -> None:
        self.repository.save(event)


@dataclass
class LocalNotificationService(NotificationService):
    """Local notification adapter records no external delivery."""

    sent: list[tuple[str, str]] = field(default_factory=list)

    def notify(self, recipient: str, message: str) -> None:
        self.sent.append((recipient, message))


class LocalPermissionService(PermissionService):
    """Allow local development actions; authorization policy is future work."""

    def is_allowed(self, actor: str, action: str, resource: str) -> bool:
        del actor, action, resource
        return True


@dataclass(frozen=True)
class LocalServices:
    event_bus: LocalEventBus
    queue_service: LocalQueueManager
    notification_service: LocalNotificationService
    event_repository: LocalEventRepository
    permission_service: LocalPermissionService


def build_local_services() -> LocalServices:
    repository = LocalEventRepository()
    return LocalServices(
        event_bus=LocalEventBus(repository),
        queue_service=LocalQueueManager(),
        notification_service=LocalNotificationService(),
        event_repository=repository,
        permission_service=LocalPermissionService(),
    )
