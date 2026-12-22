"""Contract-driven event creation and publication."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Protocol
from uuid import uuid4

from backend.validation import ContractValidationError, EventValidator


class EventPublisher(Protocol):
    def publish_event(self, event: dict[str, Any]) -> Any: ...


class EventProducer:
    def __init__(self, validator: EventValidator, event_bus: EventPublisher, event_repository: Any = None) -> None:
        self.validator = validator
        self.event_bus = event_bus
        self.event_repository = event_repository

    def create_event(self, request: dict[str, Any]) -> dict[str, Any]:
        if not isinstance(request, dict):
            raise ValueError("Request must be a JSON object")
        event = dict(request)
        event.setdefault("eventId", str(uuid4()))
        event.setdefault("schemaVersion", "1.0")
        event.setdefault("timestamp", datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z"))
        return event

    def validate_event(self, event: dict[str, Any]) -> None:
        try:
            self.validator.validate_event(event)
        except Exception as exc:
            self._record_validation(event, "VALIDATION_FAILED", getattr(exc, "errors", [str(exc)]))
            raise
        self._record_validation(event, "VALIDATED", [])

    def publish_event(self, event: dict[str, Any]) -> Any:
        self.validate_event(event)
        if self.event_repository is not None:
            existing = self.event_repository.get(event["eventId"]) if hasattr(self.event_repository, "get") else None
            if existing is not None:
                if existing != event:
                    raise ContractValidationError(
                        "eventId is already associated with a different event payload",
                        code="EVENT_ID_CONFLICT",
                    )
                return {"success": True, "status": "DUPLICATE", "message": "Event was already published"}
            self.event_repository.save(event)
        return self.event_bus.publish_event(event)

    def create_and_publish(self, request: dict[str, Any]) -> tuple[dict[str, Any], Any]:
        event = self.create_event(request)
        publication = self.publish_event(event)
        return event, publication

    def _record_validation(self, event: dict[str, Any], status: str, errors: list[str]) -> None:
        recorder = getattr(self.event_repository, "record_validation", None)
        if recorder is not None:
            recorder(event.get("eventId"), event.get("eventType"), event.get("schemaVersion"), status, errors)
