"""Storage-facing types and the interface consumers can depend on."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Protocol


@dataclass(frozen=True)
class EventArchive:
    id: int
    event_id: str
    event_type: str
    schema_version: str | None
    source: str | None
    original_timestamp: str | None
    payload: str
    archived_at: str


@dataclass(frozen=True)
class ProcessingLog:
    id: int
    event_id: str
    event_type: str
    consumer_name: str
    queue_name: str
    status: str
    attempt_number: int
    received_at: str
    processed_at: str | None
    error_message: str | None


@dataclass(frozen=True)
class DeadLetterEvent:
    id: int
    event_id: str
    event_type: str
    consumer_name: str
    payload: str
    error_message: str
    retry_count: int
    failed_at: str
    status: str


@dataclass(frozen=True)
class ReplayLog:
    id: int
    event_id: str
    replayed_by: str
    replayed_at: str
    replay_status: str
    message: str | None


class Repository(Protocol):
    """Persistence boundary for later consumer, replay, and cloud adapters."""

    def archive_event(self, event: dict[str, Any] | str) -> EventArchive: ...

    def get_archive(self, event_id: str) -> EventArchive | None: ...

    def record_processing_attempt(
        self, *, event_id: str, event_type: str, consumer_name: str,
        queue_name: str, attempt_number: int, status: str = "PROCESSING",
        error_message: str | None = None,
    ) -> ProcessingLog: ...

    def finish_processing_attempt(
        self, log_id: int, *, status: str, error_message: str | None = None,
    ) -> ProcessingLog: ...

    def mark_processed(self, event_id: str, consumer_name: str) -> bool: ...

    def complete_processing_attempt(self, log_id: int, *, event_id: str, consumer_name: str) -> bool: ...

    def was_processed(self, event_id: str, consumer_name: str) -> bool: ...

    def add_dead_letter(
        self, *, event_id: str, event_type: str, consumer_name: str,
        payload: dict[str, Any] | str, error_message: str, retry_count: int,
        status: str = "OPEN",
    ) -> DeadLetterEvent: ...

    def record_replay(
        self, *, event_id: str, replayed_by: str, replay_status: str,
        message: str | None = None,
    ) -> ReplayLog: ...


def event_json(event: dict[str, Any] | str) -> str:
    """Serialize an event without changing its envelope or detail fields."""
    import json

    if isinstance(event, str):
        # Validate that stored input is JSON while preserving its exact text.
        json.loads(event)
        return event
    return json.dumps(event, ensure_ascii=False, separators=(",", ":"))
