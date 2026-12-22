from typing import Any

from backend.consumers.base_consumer import BaseConsumer
from queues.constants import ORDER_PROCESSING_QUEUE


class OrderConsumer(BaseConsumer):
    consumer_name = "OrderConsumer"
    queue_name = ORDER_PROCESSING_QUEUE
    event_type = "OrderCreated"

    def process_event(self, event: dict[str, Any]) -> dict[str, Any]:
        detail = event.get("detail") or {}
        return {"orderId": detail.get("orderId"), "customerId": detail.get("customerId"),
                "amount": detail.get("amount"), "currency": detail.get("currency")}
