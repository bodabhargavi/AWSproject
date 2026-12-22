from typing import Any

from backend.consumers.base_consumer import BaseConsumer
from queues.constants import NOTIFICATION_QUEUE


class NotificationConsumer(BaseConsumer):
    consumer_name = "NotificationConsumer"
    queue_name = NOTIFICATION_QUEUE
    event_type = "PaymentFailed"

    def process_event(self, event: dict[str, Any]) -> dict[str, Any]:
        detail = event.get("detail") or {}
        return {"notification": "customer_payment_failure", "orderId": detail.get("orderId"),
                "paymentId": detail.get("paymentId"), "customerId": detail.get("customerId")}
