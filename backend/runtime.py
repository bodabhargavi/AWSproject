"""Wire Member 3 services to Member 2's shared local bus and queues."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from backend.consumers import CancellationConsumer, DeliveryConsumer, NotificationConsumer, OrderConsumer
from backend.database import Database, SQLiteRepository
from backend.integration.member2_adapters import Member2EventBusAdapter, Member2QueueAdapter
from backend.replay import ReplayService
from backend.validation import EventValidator


@dataclass
class RuntimeServices:
    repository: SQLiteRepository
    queue: Member2QueueAdapter
    event_bus: Member2EventBusAdapter
    validator: EventValidator
    consumers: dict[str, Any]
    replay: ReplayService


def build_services(database_path: str | None = None) -> RuntimeServices:
    repository = SQLiteRepository(Database(database_path))
    queue = Member2QueueAdapter()
    event_bus = Member2EventBusAdapter()
    validator = EventValidator()
    consumers_list = [OrderConsumer(repository, queue), DeliveryConsumer(repository, queue),
                      NotificationConsumer(repository, queue), CancellationConsumer(repository, queue)]
    consumers = {consumer.consumer_name: consumer for consumer in consumers_list}
    return RuntimeServices(repository, queue, event_bus, validator, consumers,
                           ReplayService(repository, event_bus, validator))


def resolve_consumer(services: RuntimeServices, name: str) -> Any | None:
    aliases = {consumer.consumer_name.removesuffix("Consumer").lower(): consumer
               for consumer in services.consumers.values()}
    return services.consumers.get(name) or aliases.get(name.lower())
