"""Environment-backed application settings with safe local defaults."""

import os
from dataclasses import dataclass
from secrets import token_urlsafe


@dataclass(frozen=True)
class Settings:
    environment: str = "local"
    adapter_mode: str = "local"
    aws_region: str | None = None
    aws_event_bus_name: str | None = None
    aws_event_source: str = "enterprise.event-mesh"
    aws_event_detail_type: str = "EnterpriseEvent"
    aws_sns_topic_arn: str | None = None
    aws_sqs_queue_urls: str | None = None
    aws_dynamodb_table: str | None = None
    auth_secret: str = ""


def get_settings() -> Settings:
    """Load local or explicitly configured AWS adapter settings."""
    mode = os.getenv("EVENT_MESH_ADAPTER_MODE", "local").strip().lower()
    if mode not in {"local", "aws"}:
        raise ValueError("EVENT_MESH_ADAPTER_MODE must be 'local' or 'aws'")
    environment = os.getenv("EVENT_MESH_ENVIRONMENT") or ("aws" if mode == "aws" else "local")
    region = os.getenv("AWS_REGION") or os.getenv("AWS_DEFAULT_REGION")
    if mode == "aws" and not region:
        raise ValueError("AWS_REGION is required in AWS adapter mode")
    secret = os.getenv("EVENT_MESH_AUTH_SECRET")
    if not secret:
        if mode == "aws" or environment != "local":
            raise ValueError("Set EVENT_MESH_AUTH_SECRET outside local development")
        secret = token_urlsafe(32)
    elif environment != "local" and len(secret) < 32:
        raise ValueError("EVENT_MESH_AUTH_SECRET must contain at least 32 characters outside local development")
    return Settings(
        environment=environment,
        adapter_mode=mode,
        aws_region=region,
        aws_event_bus_name=os.getenv("EVENT_MESH_EVENT_BUS_NAME"),
        aws_event_source=os.getenv("EVENT_MESH_EVENT_SOURCE", "enterprise.event-mesh"),
        aws_event_detail_type=os.getenv("EVENT_MESH_EVENT_DETAIL_TYPE", "EnterpriseEvent"),
        aws_sns_topic_arn=os.getenv("EVENT_MESH_SNS_TOPIC_ARN"),
        aws_sqs_queue_urls=os.getenv("EVENT_MESH_SQS_QUEUE_URLS"),
        aws_dynamodb_table=os.getenv("EVENT_MESH_DYNAMODB_TABLE"),
        auth_secret=secret,
    )
