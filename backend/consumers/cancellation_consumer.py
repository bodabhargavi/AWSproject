from typing import Any

from backend.consumers.base_consumer import BaseConsumer
from queues.constants import CANCELLATION_QUEUE


class CancellationConsumer(BaseConsumer):
    consumer_name = "CancellationConsumer"
    queue_name = CANCELLATION_QUEUE
    event_type = "OrderCancelled"

    def process_event(self, event: dict[str, Any]) -> dict[str, Any]:
        detail = event.get("detail") or {}
        return {"cancellation": "recorded", "orderId": detail.get("orderId"),
                "reason": detail.get("reason"), "customerId": detail.get("customerId")}
