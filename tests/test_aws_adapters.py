import json

import pytest

from backend.aws.adapters import DynamoDBEventStore, EventBridgePublisher, SNSPublisher, SQSQueueAdapter


class FakeEventBridge:
    def __init__(self, response):
        self.response = response
        self.entries = None

    def put_events(self, Entries):
        self.entries = Entries
        return self.response


def test_eventbridge_publisher_preserves_versioned_envelope():
    client = FakeEventBridge({"FailedEntryCount": 0, "Entries": [{"EventId": "aws-id"}]})
    publisher = EventBridgePublisher(client, "configured-bus", "configured.source", "OrderCreated")
    event = {"eventId": "evt-1", "eventType": "OrderCreated", "schemaVersion": "2.0", "detail": {"orderId": "O1"}}
    result = publisher.publish_event(event)
    assert result["success"] is True
    assert json.loads(client.entries[0]["Detail"]) == event
    assert client.entries[0]["EventBusName"] == "configured-bus"


def test_eventbridge_publisher_surfaces_failed_entries():
    publisher = EventBridgePublisher(FakeEventBridge({"FailedEntryCount": 1, "Entries": [{"ErrorCode": "Denied"}]}),
                                     "configured-bus", "source", "type")
    with pytest.raises(RuntimeError, match="Denied"):
        publisher.publish_event({"eventId": "e"})


class FakeSQS:
    def receive_message(self, **kwargs):
        return {"Messages": [{"Body": json.dumps({"detail": {"eventId": "e", "eventType": "OrderCreated"}}),
                               "ReceiptHandle": "receipt", "Attributes": {"ApproximateReceiveCount": "2"}}]}


def test_sqs_adapter_extracts_event_and_attempt_count():
    queue = SQSQueueAdapter(FakeSQS(), {"orders": "https://sqs.example/orders"})
    message = queue.receive_event("orders")
    assert message == {"event": {"eventId": "e", "eventType": "OrderCreated"},
                       "receipt_handle": "receipt", "attempt_count": 2}


def test_sqs_acknowledges_only_after_consumer_success():
    class Client(FakeSQS):
        def __init__(self): self.deleted = []
        def delete_message(self, **kwargs): self.deleted.append(kwargs)
    client = Client()
    queue = SQSQueueAdapter(client, {"orders": "queue-url"})
    assert queue.acknowledge_event("orders", "receipt") is True
    assert client.deleted == [{"QueueUrl": "queue-url", "ReceiptHandle": "receipt"}]
    assert queue.retain_for_redrive("orders", "receipt") is True
    assert len(client.deleted) == 1


def test_dynamodb_and_sns_adapters_use_configured_resources():
    class Table:
        def __init__(self): self.items = []
        def put_item(self, **kwargs): self.items.append(kwargs["Item"])
    class Topic:
        def __init__(self): self.arguments = None
        def publish(self, **kwargs): self.arguments = kwargs; return {"MessageId": "message-1"}
    table, topic = Table(), Topic()
    DynamoDBEventStore(table).put_event({"eventId": "evt", "eventType": "OrderCreated", "detail": {"orderId": "O1"}})
    result = SNSPublisher(topic, "configured-topic-arn").publish({"eventId": "evt"})
    assert table.items[0]["eventId"] == "evt"
    assert json.loads(table.items[0]["payload"])["detail"]["orderId"] == "O1"
    assert topic.arguments["TopicArn"] == "configured-topic-arn"
    assert result == {"messageId": "message-1"}
