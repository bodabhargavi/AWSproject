"""Stable names shared across API, service, and adapter layers."""

SERVICE_MODE_LOCAL = "local"

EVENT_STATUSES = (
    "RECEIVED",
    "VALIDATION_FAILED",
    "VALIDATED",
    "ROUTED",
    "PROCESSING",
    "SUCCESS",
    "FAILED",
    "RETRYING",
    "DLQ",
    "REPLAYED",
)

QUEUE_NAMES = (
    "order_processing_queue",
    "delivery_queue",
    "notification_queue",
    "cancellation_queue",
    "event_failure_dlq",
)

CONSUMER_NAMES = ("order", "delivery", "notification", "cancellation")

CONSUMER_EVENT_TYPES = {
    "OrderConsumer": frozenset({"OrderCreated"}),
    "DeliveryConsumer": frozenset({"PaymentCompleted"}),
    "NotificationConsumer": frozenset({"PaymentFailed"}),
    "CancellationConsumer": frozenset({"OrderCancelled"}),
}
