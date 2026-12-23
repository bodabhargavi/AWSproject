"""Wire Member 3 services to Member 2's shared local bus and queues."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from backend.consumers import CancellationConsumer, DeliveryConsumer, NotificationConsumer, OrderConsumer
from backend.database import Database, SQLiteRepository
from backend.integration.member2_adapters import Member2EventBusAdapter, Member2QueueAdapter
from backend.replay import ReplayService
from backend.validation import EventValidator
from backend.config import Settings


@dataclass
class RuntimeServices:
    repository: SQLiteRepository
    queue: Member2QueueAdapter
    event_bus: Member2EventBusAdapter
    validator: EventValidator
    consumers: dict[str, Any]
    replay: ReplayService


def build_services(database_path: str | None = None, settings: Settings | None = None) -> RuntimeServices:
    settings = settings or Settings()
    repository = SQLiteRepository(Database(database_path))
    queue = Member2QueueAdapter()
    event_bus = Member2EventBusAdapter()
    sns_publisher = None
    if settings.adapter_mode == "aws":
        import json
        from backend.aws.adapters import (AWSClients, DynamoDBEventStore, DynamoDBMirroredRepository,
                                          EventBridgePublisher, SNSPublisher, SQSQueueAdapter)
        if not settings.aws_event_bus_name:
            raise ValueError("EVENT_MESH_EVENT_BUS_NAME is required in AWS adapter mode")
        if not settings.aws_sqs_queue_urls:
            raise ValueError("EVENT_MESH_SQS_QUEUE_URLS is required in AWS adapter mode")
        try:
            queue_urls = json.loads(settings.aws_sqs_queue_urls)
        except json.JSONDecodeError as exc:
            raise ValueError("EVENT_MESH_SQS_QUEUE_URLS must be a JSON object") from exc
        if not isinstance(queue_urls, dict):
            raise ValueError("EVENT_MESH_SQS_QUEUE_URLS must be a JSON object")
        expected_queues = {OrderConsumer.queue_name, DeliveryConsumer.queue_name,
                           NotificationConsumer.queue_name, CancellationConsumer.queue_name}
        if not expected_queues.issubset(queue_urls):
            raise ValueError("EVENT_MESH_SQS_QUEUE_URLS must configure all four consumer queue names")
        if not settings.aws_dynamodb_table:
            raise ValueError("EVENT_MESH_DYNAMODB_TABLE is required in AWS adapter mode")
        if not settings.aws_sns_topic_arn:
            raise ValueError("EVENT_MESH_SNS_TOPIC_ARN is required in AWS adapter mode")
        clients = AWSClients(settings.aws_region)
        queue = SQSQueueAdapter(clients.client("sqs"), queue_urls)
        event_bus = EventBridgePublisher(clients.client("events"), settings.aws_event_bus_name,
                                         settings.aws_event_source, settings.aws_event_detail_type)
        if settings.aws_dynamodb_table:
            table = clients.session.resource("dynamodb").Table(settings.aws_dynamodb_table)
            repository = DynamoDBMirroredRepository(repository, DynamoDBEventStore(table))
        if settings.aws_sns_topic_arn:
            sns_publisher = SNSPublisher(clients.client("sns"), settings.aws_sns_topic_arn)
    validator = EventValidator()
    notification = NotificationConsumer(repository, queue, sns_publisher=sns_publisher)
    consumers_list = [OrderConsumer(repository, queue), DeliveryConsumer(repository, queue),
                      notification, CancellationConsumer(repository, queue)]
    consumers = {consumer.consumer_name: consumer for consumer in consumers_list}
    return RuntimeServices(repository, queue, event_bus, validator, consumers,
                           ReplayService(repository, event_bus, validator))


def resolve_consumer(services: RuntimeServices, name: str) -> Any | None:
    aliases = {consumer.consumer_name.removesuffix("Consumer").lower(): consumer
               for consumer in services.consumers.values()}
    return services.consumers.get(name) or aliases.get(name.lower())
