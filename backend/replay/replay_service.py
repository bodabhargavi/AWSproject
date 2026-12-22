"""Replay archived or failed events through Member 2's shared event bus."""

from __future__ import annotations

import json
from typing import Any, Protocol

from backend.database.repository import SQLiteRepository


class EventBusPublisher(Protocol):
    def publish(self, event: dict[str, Any]) -> dict[str, Any]: ...


class ReplayService:
    def __init__(self, repository: SQLiteRepository, event_bus: EventBusPublisher) -> None:
        self.repository = repository
        self.event_bus = event_bus

    def replay(self, event_id: str, *, replayed_by: str = "system") -> dict[str, Any]:
        archived = self.repository.get_archive(event_id)
        if archived is not None:
            payload = archived.payload
        else:
            matches = self.repository.get_dead_letters(event_id)
            if not matches:
                self.repository.record_replay(event_id=event_id, replayed_by=replayed_by,
                                              replay_status="FAILED", message="Event not found in archive or DLQ")
                return {"success": False, "message": "Event not found", "eventId": event_id}
            payload = matches[0].payload
            self.repository.archive_event(payload)
        event = json.loads(payload)
        try:
            result = self.event_bus.publish(event)
            success = bool(result.get("success"))
            message = result.get("message", "Submitted to shared event bus")
            self.repository.record_replay(event_id=event_id, replayed_by=replayed_by,
                                          replay_status="SUBMITTED" if success else "FAILED", message=str(message))
            return {"success": success, "message": str(message), "eventId": event_id, "data": result}
        except Exception as exc:
            reason = str(exc) or type(exc).__name__
            self.repository.record_replay(event_id=event_id, replayed_by=replayed_by,
                                          replay_status="FAILED", message=reason)
            return {"success": False, "message": "Replay submission failed", "eventId": event_id,
                    "error": {"reason": reason}}
