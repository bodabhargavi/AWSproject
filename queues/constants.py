"""Queue names owned by the local Member 2 queue implementation."""

ORDER_PROCESSING_QUEUE = "order_processing_queue"
DELIVERY_QUEUE = "delivery_queue"
NOTIFICATION_QUEUE = "notification_queue"
CANCELLATION_QUEUE = "cancellation_queue"
EVENT_FAILURE_DLQ = "event_failure_dlq"

QUEUE_NAMES = frozenset({
    ORDER_PROCESSING_QUEUE,
    DELIVERY_QUEUE,
    NOTIFICATION_QUEUE,
    CANCELLATION_QUEUE,
    EVENT_FAILURE_DLQ,
})
