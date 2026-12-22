"""Thin adapters over Member 2's existing module functions."""

from typing import Any

from event_bus.event_bus import publish_event
from queues.queue_manager import acknowledge_event, get_queue_stats, receive_event, reject_event


class Member2QueueAdapter:
    def get_queue_stats(self, queue_name: str | None = None) -> Any:
        return get_queue_stats(queue_name)

    def receive_event(self, queue_name: str) -> dict[str, Any] | None:
        return receive_event(queue_name)

    def acknowledge_event(self, queue_name: str, receipt_handle: str) -> bool:
        return acknowledge_event(queue_name, receipt_handle)

    def reject_event(self, queue_name: str, receipt_handle: str, reason: str) -> bool:
        return reject_event(queue_name, receipt_handle, reason)


class Member2EventBusAdapter:
    def publish(self, event: dict[str, Any]) -> dict[str, Any]:
        return publish_event(event)

    def publish_event(self, event: dict[str, Any]) -> dict[str, Any]:
        """Match Member 1's publisher port while delegating to Member 2's bus."""
        return self.publish(event)
