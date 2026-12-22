"""Shared event envelope and standard service response models."""

from datetime import datetime
from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class EventEnvelope(BaseModel):
    """Common event envelope; event-specific contract checks arrive in Phase 2."""

    model_config = ConfigDict(extra="allow")

    event_id: UUID = Field(alias="eventId")
    event_type: str = Field(alias="eventType", min_length=1)
    schema_version: str = Field(alias="schemaVersion", min_length=1)
    timestamp: datetime
    source: str = Field(min_length=1)
    detail: dict[str, Any]


class ProcessingResponse(BaseModel):
    """Consistent response shape for future processing services."""

    success: bool
    status: Literal["SUCCESS", "FAILED"]
    message: str
    event_id: str | None = Field(default=None, alias="eventId")
    data: dict[str, Any] | None = None
    error: dict[str, Any] | None = None
