"""Schema registry and event envelope validator."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from jsonschema import Draft202012Validator, FormatChecker


class ContractValidationError(ValueError):
    def __init__(self, message: str, *, code: str = "INVALID_EVENT", errors: list[str] | None = None) -> None:
        super().__init__(message)
        self.code = code
        self.errors = errors or [message]


class EventValidator:
    def __init__(self, contracts_dir: str | Path | None = None) -> None:
        self.contracts_dir = Path(contracts_dir) if contracts_dir else Path(__file__).resolve().parents[2] / "contracts"
        self._schemas: dict[tuple[str, str], dict[str, Any]] = {}
        self._load_registry()

    def _load_registry(self) -> None:
        for schema_path in self.contracts_dir.glob("*/*.json"):
            event_type = schema_path.parent.name
            version = schema_path.stem.removeprefix("v")
            with schema_path.open(encoding="utf-8") as source:
                schema = json.load(source)
            Draft202012Validator.check_schema(schema)
            self._schemas[(event_type, version)] = schema

    @property
    def supported_contracts(self) -> dict[str, list[str]]:
        result: dict[str, list[str]] = {}
        for event_type, version in self._schemas:
            result.setdefault(event_type, []).append(version)
        return {key: sorted(versions) for key, versions in result.items()}

    def validate_event(self, event: dict[str, Any]) -> None:
        if not isinstance(event, dict):
            raise ContractValidationError("Event must be a JSON object", code="INVALID_ENVELOPE")
        event_type, version = event.get("eventType"), event.get("schemaVersion")
        if not isinstance(event_type, str) or not isinstance(version, str):
            raise ContractValidationError("eventType and schemaVersion are required", code="INVALID_ENVELOPE")
        schema = self._schemas.get((event_type, version))
        if schema is None:
            raise ContractValidationError(
                f"Unsupported event contract: {event_type} version {version}",
                code="UNSUPPORTED_CONTRACT",
            )
        validator = Draft202012Validator(schema, format_checker=FormatChecker())
        errors = sorted(validator.iter_errors(event), key=lambda error: (list(map(str, error.absolute_path)), error.message))
        if errors:
            messages = [f"{'.'.join(map(str, error.absolute_path)) or '$'}: {error.message}" for error in errors]
            raise ContractValidationError("Event does not match its registered schema", errors=messages)
