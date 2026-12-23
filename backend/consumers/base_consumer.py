"""Queue-backed processing common to the independent consumers."""

from __future__ import annotations

from typing import Any, Callable, Protocol

from backend.database.models import Repository


class QueueClient(Protocol):
    def receive_event(self, queue_name: str) -> dict[str, Any] | None: ...
    def acknowledge_event(self, queue_name: str, receipt_handle: str) -> bool: ...
    def reject_event(self, queue_name: str, receipt_handle: str, reason: str) -> bool: ...


class BaseConsumer:
    consumer_name = "BaseConsumer"
    queue_name = ""
    event_type = ""

    def __init__(self, repository: Repository, queue: QueueClient, max_attempts: int = 3) -> None:
        if max_attempts < 1:
            raise ValueError("max_attempts must be at least one")
        self.repository = repository
        self.queue = queue
        self.max_attempts = max_attempts

    @property
    def status(self) -> str:
        return "RUNNING"

    def process_event(self, event: dict[str, Any]) -> dict[str, Any]:
        """Consumer-specific business behavior, intentionally local and synchronous."""
        raise NotImplementedError

    def process_one(self, *, force_failure: bool = False) -> dict[str, Any] | None:
        message = self.queue.receive_event(self.queue_name)
        if message is None:
            return None
        event = message["event"]
        receipt = message["receipt_handle"]
        attempt = int(message.get("attempt_count", 1))
        event_id = event.get("eventId", "")
        event_type = event.get("eventType", "")
        log = self.repository.record_processing_attempt(
            event_id=event_id, event_type=event_type, consumer_name=self.consumer_name,
            queue_name=self.queue_name, attempt_number=attempt,
        )
        try:
            self.repository.archive_event(event)
            if self.repository.was_processed(event_id, self.consumer_name):
                self.repository.finish_processing_attempt(log.id, status="DUPLICATE")
                self.queue.acknowledge_event(self.queue_name, receipt)
                return {"eventId": event_id, "consumer": self.consumer_name, "status": "DUPLICATE"}
            if event_type != self.event_type:
                raise ValueError(f"{self.consumer_name} cannot process {event_type!r}")
            if force_failure:
                raise RuntimeError("Development failure injection")
            result = self.process_event(event)
            self.repository.complete_processing_attempt(log.id, event_id=event_id, consumer_name=self.consumer_name)
            self.queue.acknowledge_event(self.queue_name, receipt)
            return {"eventId": event_id, "consumer": self.consumer_name, "status": "SUCCESS", "result": result}
        except Exception as exc:
            reason = str(exc) or type(exc).__name__
            self.repository.finish_processing_attempt(log.id, status="FAILED", error_message=reason)
            if attempt >= self.max_attempts:
                self.repository.add_dead_letter(
                    event_id=event_id, event_type=event_type, consumer_name=self.consumer_name,
                    payload=event, error_message=reason, retry_count=attempt,
                )
                redrive = getattr(self.queue, "retain_for_redrive", None)
                if redrive is None:
                    self.queue.acknowledge_event(self.queue_name, receipt)
                else:
                    redrive(self.queue_name, receipt)
                return {"eventId": event_id, "consumer": self.consumer_name, "status": "DLQ", "error": reason}
            self.queue.reject_event(self.queue_name, receipt, reason)
            return {"eventId": event_id, "consumer": self.consumer_name, "status": "RETRYING", "error": reason}

    def process_available(self, *, limit: int = 100, force_failure: bool = False) -> list[dict[str, Any]]:
        outcomes = []
        for _ in range(max(0, limit)):
            outcome = self.process_one(force_failure=force_failure)
            if outcome is None:
                break
            outcomes.append(outcome)
        return outcomes
