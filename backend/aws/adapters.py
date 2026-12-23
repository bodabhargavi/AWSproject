"""Boto3 service adapters; resource creation is intentionally out of scope."""

from __future__ import annotations

import json
import logging
from typing import Any

logger = logging.getLogger("event_mesh.aws")

class AWSClients:
    def __init__(self, region_name: str):
        try:
            import boto3
        except ImportError as exc:
            raise RuntimeError("AWS adapter mode requires boto3; install requirements.txt") from exc
        self.session = boto3.session.Session(region_name=region_name)

    def client(self, service: str):
        return self.session.client(service)


class EventBridgePublisher:
    def __init__(self, client, event_bus_name: str, source: str, detail_type: str):
        self.client, self.event_bus_name = client, event_bus_name
        self.source, self.detail_type = source, detail_type

    def publish_event(self, event: dict[str, Any]) -> dict[str, Any]:
        response = self.client.put_events(Entries=[{
            "EventBusName": self.event_bus_name, "Source": self.source,
            "DetailType": self.detail_type, "Detail": json.dumps(event, separators=(",", ":")),
        }])
        entry = response.get("Entries", [{}])[0]
        if response.get("FailedEntryCount", 0) or entry.get("ErrorCode"):
            logger.error("EventBridge rejected event", extra={"event_id": event.get("eventId"),
                                                                "error_code": entry.get("ErrorCode")})
            raise RuntimeError(f"EventBridge rejected event: {entry.get('ErrorMessage', entry.get('ErrorCode'))}")
        return {"success": True, "eventId": event.get("eventId"), "eventBridgeId": entry.get("EventId")}

    publish = publish_event


class SQSQueueAdapter:
    """Implements Member 3's queue port over configured queue URLs."""
    def __init__(self, client, queue_urls: dict[str, str], visibility_timeout: int = 30):
        self.client, self.queue_urls, self.visibility_timeout = client, queue_urls, visibility_timeout

    def _url(self, name: str) -> str:
        try:
            return self.queue_urls[name]
        except KeyError as exc:
            raise KeyError(f"No SQS queue URL configured for {name}") from exc

    def receive_event(self, queue_name: str) -> dict[str, Any] | None:
        result = self.client.receive_message(QueueUrl=self._url(queue_name), MaxNumberOfMessages=1,
                                             WaitTimeSeconds=1, VisibilityTimeout=self.visibility_timeout,
                                             AttributeNames=["ApproximateReceiveCount"])
        messages = result.get("Messages", [])
        if not messages:
            return None
        message = messages[0]
        try:
            body = json.loads(message["Body"])
            event = body.get("detail", body) if isinstance(body, dict) else body
        except (ValueError, TypeError) as exc:
            raise ValueError("SQS message body must contain a JSON event envelope") from exc
        if not isinstance(event, dict):
            raise ValueError("SQS message body must contain a JSON event envelope")
        return {"event": event, "receipt_handle": message["ReceiptHandle"],
                "attempt_count": int(message.get("Attributes", {}).get("ApproximateReceiveCount", "1"))}

    def acknowledge_event(self, queue_name: str, receipt_handle: str) -> bool:
        self.client.delete_message(QueueUrl=self._url(queue_name), ReceiptHandle=receipt_handle)
        return True

    def reject_event(self, queue_name: str, receipt_handle: str, reason: str) -> bool:
        # Leave it undeleted so visibility timeout/redrive policy handles retry and DLQ.
        return True

    def retain_for_redrive(self, queue_name: str, receipt_handle: str) -> bool:
        """Leave the failed receipt undeleted so its SQS redrive policy can move it to DLQ."""
        return True

    def get_queue_stats(self, queue_name: str | None = None) -> list[dict[str, Any]]:
        names = [queue_name] if queue_name else list(self.queue_urls)
        rows = []
        for name in names:
            attrs = self.client.get_queue_attributes(QueueUrl=self._url(name), AttributeNames=[
                "ApproximateNumberOfMessages", "ApproximateNumberOfMessagesNotVisible"])["Attributes"]
            rows.append({"queueName": name, "pendingMessages": int(attrs.get("ApproximateNumberOfMessages", 0)),
                         "inFlightMessages": int(attrs.get("ApproximateNumberOfMessagesNotVisible", 0))})
        return rows[0] if queue_name else rows


class SNSPublisher:
    def __init__(self, client, topic_arn: str):
        self.client, self.topic_arn = client, topic_arn

    def publish(self, message: dict[str, Any], subject: str = "Event Mesh notification") -> dict[str, Any]:
        try:
            result = self.client.publish(TopicArn=self.topic_arn, Subject=subject[:100],
                                         Message=json.dumps(message, separators=(",", ":")))
        except Exception:
            logger.exception("SNS publish failed", extra={"topic_arn": self.topic_arn,
                                                           "event_id": message.get("eventId")})
            raise
        return {"messageId": result["MessageId"]}


class DynamoDBEventStore:
    """Event archive mirror using a pre-created table with PK=eventId."""
    def __init__(self, table):
        self.table = table

    def put_event(self, event: dict[str, Any]) -> None:
        try:
            self.table.put_item(Item={"eventId": event["eventId"], "eventType": event["eventType"],
                                      "schemaVersion": event.get("schemaVersion", "1.0"),
                                      "source": event.get("source", ""), "timestamp": event.get("timestamp", ""),
                                      "payload": json.dumps(event, separators=(",", ":"))})
        except Exception:
            logger.exception("DynamoDB event mirror write failed", extra={"event_id": event.get("eventId")})
            raise


class DynamoDBMirroredRepository:
    """Keep SQLite operational traceability and mirror archived envelopes to DynamoDB."""
    def __init__(self, local_repository, event_store: DynamoDBEventStore):
        self.local_repository, self.event_store = local_repository, event_store

    def __getattr__(self, name):
        return getattr(self.local_repository, name)

    def archive_event(self, event):
        row = self.local_repository.archive_event(event)
        parsed = json.loads(row.payload)
        self.event_store.put_event(parsed)
        return row

    def save(self, event):
        self.archive_event(event)
