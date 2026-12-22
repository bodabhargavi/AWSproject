from typing import Any

from backend.consumers.base_consumer import BaseConsumer
from queues.constants import DELIVERY_QUEUE


class DeliveryConsumer(BaseConsumer):
    consumer_name = "DeliveryConsumer"
    queue_name = DELIVERY_QUEUE
    event_type = "PaymentCompleted"

    def process_event(self, event: dict[str, Any]) -> dict[str, Any]:
        detail = event.get("detail") or {}
        return {"workflow": "delivery_initiated", "orderId": detail.get("orderId"),
                "paymentId": detail.get("paymentId"), "amount": detail.get("amount")}
