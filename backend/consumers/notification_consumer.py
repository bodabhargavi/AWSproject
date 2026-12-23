from typing import Any

from backend.consumers.base_consumer import BaseConsumer
from queues.constants import NOTIFICATION_QUEUE


class NotificationConsumer(BaseConsumer):
    consumer_name = "NotificationConsumer"
    queue_name = NOTIFICATION_QUEUE
    event_type = "PaymentFailed"

    def __init__(self, repository, queue, max_attempts: int = 3, sns_publisher=None):
        super().__init__(repository, queue, max_attempts)
        self.sns_publisher = sns_publisher

    def process_event(self, event: dict[str, Any]) -> dict[str, Any]:
        detail = event.get("detail") or {}
        notification = {"notification": "customer_payment_failure", "orderId": detail.get("orderId"),
                        "paymentId": detail.get("paymentId"), "customerId": detail.get("customerId")}
        if self.sns_publisher is not None:
            self.sns_publisher.publish({"eventId": event.get("eventId"), **notification})
        return notification
