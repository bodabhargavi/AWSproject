"""SQLite implementation of the storage repository interface."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from typing import Any, TypeVar

from .db import Database
from .models import DeadLetterEvent, EventArchive, ProcessingLog, ReplayLog, event_json

T = TypeVar("T")


def _now() -> str:
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


def _record(row: Any, cls: type[T]) -> T:
    return cls(**dict(row))


class SQLiteRepository:
    """SQLite-backed persistence; callers can target the Repository protocol."""

    def __init__(self, database: Database) -> None:
        self.database = database

    def create_user(self, email: str, password_hash: str, role: str,
                    assigned_consumer: str | None = None) -> dict[str, Any]:
        email = email.strip().lower()
        if role not in {"producer", "consumer", "administrator"}:
            raise ValueError("Invalid user role")
        if role == "consumer" and not assigned_consumer:
            raise ValueError("Consumer accounts require an assigned consumer")
        if role != "consumer" and assigned_consumer is not None:
            raise ValueError("Only Consumer accounts may have a consumer assignment")
        with self.database.connect() as connection:
            try:
                cursor = connection.execute(
                    "INSERT INTO app_users(email,password_hash,role,assigned_consumer,created_at) VALUES(?,?,?,?,?)",
                    (email, password_hash, role, assigned_consumer, _now()),
                )
            except Exception as exc:
                if "UNIQUE" in str(exc).upper():
                    raise ValueError("An account with this email already exists") from exc
                raise
            return dict(connection.execute("SELECT * FROM app_users WHERE id=?", (cursor.lastrowid,)).fetchone())

    def get_user_by_email(self, email: str) -> dict[str, Any] | None:
        with self.database.connect() as connection:
            row = connection.execute("SELECT * FROM app_users WHERE email=? COLLATE NOCASE", (email.strip(),)).fetchone()
            return dict(row) if row else None

    def get_user_by_id(self, user_id: int) -> dict[str, Any] | None:
        with self.database.connect() as connection:
            row = connection.execute("SELECT * FROM app_users WHERE id=?", (user_id,)).fetchone()
            return dict(row) if row else None

    def list_users(self) -> list[dict[str, Any]]:
        with self.database.connect() as connection:
            return [dict(row) for row in connection.execute(
                "SELECT id,email,role,assigned_consumer,active,created_at FROM app_users ORDER BY id"
            ).fetchall()]

    def update_user(self, user_id: int, *, role: str, assigned_consumer: str | None, active: bool) -> bool:
        if role not in {"producer", "consumer", "administrator"}:
            raise ValueError("Invalid user role")
        if (role == "consumer") != bool(assigned_consumer):
            raise ValueError("Consumer accounts require one assignment; other roles cannot have one")
        with self.database.connect() as connection:
            return connection.execute(
                "UPDATE app_users SET role=?,assigned_consumer=?,active=? WHERE id=?",
                (role, assigned_consumer, int(active), user_id),
            ).rowcount == 1

    def assign_event_owner(self, event_id: str, user_id: int) -> None:
        with self.database.connect() as connection:
            connection.execute("INSERT OR IGNORE INTO event_owners(event_id,user_id) VALUES(?,?)", (event_id, user_id))

    def owns_event(self, event_id: str, user_id: int) -> bool:
        with self.database.connect() as connection:
            return connection.execute("SELECT 1 FROM event_owners WHERE event_id=? AND user_id=?",
                                      (event_id, user_id)).fetchone() is not None

    def owned_event_ids(self, user_id: int) -> set[str]:
        with self.database.connect() as connection:
            return {row[0] for row in connection.execute("SELECT event_id FROM event_owners WHERE user_id=?", (user_id,))}

    def event_ids_for_consumer(self, consumer_name: str) -> set[str]:
        with self.database.connect() as connection:
            rows = connection.execute("SELECT DISTINCT event_id FROM event_processing_logs WHERE consumer_name=?",
                                      (consumer_name,)).fetchall()
            return {row[0] for row in rows}

    @staticmethod
    def _event_fields(event: dict[str, Any] | str) -> tuple[str, dict[str, Any]]:
        payload = event_json(event)
        parsed = json.loads(payload)
        if not isinstance(parsed, dict):
            raise ValueError("event envelope must be a JSON object")
        event_id, event_type = parsed.get("eventId"), parsed.get("eventType")
        if not isinstance(event_id, str) or not event_id:
            raise ValueError("event envelope requires a non-empty eventId")
        if not isinstance(event_type, str) or not event_type:
            raise ValueError("event envelope requires a non-empty eventType")
        return payload, parsed

    def archive_event(self, event: dict[str, Any] | str) -> EventArchive:
        payload, parsed = self._event_fields(event)
        with self.database.connect() as connection:
            connection.execute(
                """INSERT OR IGNORE INTO event_archive
                   (event_id,event_type,schema_version,source,original_timestamp,payload,archived_at)
                   VALUES (?,?,?,?,?,?,?)""",
                (parsed["eventId"], parsed["eventType"], parsed.get("schemaVersion"),
                 parsed.get("source"), parsed.get("timestamp"), payload, _now()),
            )
            row = connection.execute(
                "SELECT * FROM event_archive WHERE event_id=?", (parsed["eventId"],)
            ).fetchone()
            return _record(row, EventArchive)

    def get_archive(self, event_id: str) -> EventArchive | None:
        with self.database.connect() as connection:
            row = connection.execute("SELECT * FROM event_archive WHERE event_id=?", (event_id,)).fetchone()
            return _record(row, EventArchive) if row else None

    def save(self, event: dict[str, Any]) -> None:
        self.archive_event(event)

    def get(self, event_id: str) -> dict[str, Any] | None:
        archived = self.get_archive(event_id)
        return json.loads(archived.payload) if archived is not None else None

    def record_validation(
        self, event_id: str | None, event_type: str | None,
        schema_version: str | None, status: str, errors: list[str],
    ) -> None:
        with self.database.connect() as connection:
            connection.execute(
                """INSERT INTO event_validation_logs
                   (event_id,event_type,schema_version,status,errors,received_at)
                   VALUES (?,?,?,?,?,?)""",
                (event_id, event_type, schema_version, status,
                 json.dumps(errors, ensure_ascii=False), _now()),
            )

    def list_validation_logs(self, *, limit: int = 100, offset: int = 0) -> list[dict[str, Any]]:
        with self.database.connect() as connection:
            rows = connection.execute(
                "SELECT * FROM event_validation_logs ORDER BY id DESC LIMIT ? OFFSET ?", (limit, offset)
            ).fetchall()
        result = []
        for row in rows:
            item = dict(row)
            item["errors"] = json.loads(item["errors"])
            result.append(item)
        return result

    def list_archive(self, *, limit: int = 100, offset: int = 0) -> list[EventArchive]:
        with self.database.connect() as connection:
            rows = connection.execute(
                "SELECT * FROM event_archive ORDER BY id DESC LIMIT ? OFFSET ?", (limit, offset)
            ).fetchall()
            return [_record(row, EventArchive) for row in rows]

    def record_processing_attempt(
        self, *, event_id: str, event_type: str, consumer_name: str,
        queue_name: str, attempt_number: int, status: str = "PROCESSING",
        error_message: str | None = None,
    ) -> ProcessingLog:
        with self.database.connect() as connection:
            cursor = connection.execute(
                """INSERT INTO event_processing_logs
                   (event_id,event_type,consumer_name,queue_name,status,attempt_number,received_at,error_message)
                   VALUES (?,?,?,?,?,?,?,?)""",
                (event_id, event_type, consumer_name, queue_name, status, attempt_number, _now(), error_message),
            )
            row = connection.execute("SELECT * FROM event_processing_logs WHERE id=?", (cursor.lastrowid,)).fetchone()
            return _record(row, ProcessingLog)

    def finish_processing_attempt(
        self, log_id: int, *, status: str, error_message: str | None = None,
    ) -> ProcessingLog:
        with self.database.connect() as connection:
            cursor = connection.execute(
                """UPDATE event_processing_logs SET status=?,processed_at=?,error_message=? WHERE id=?""",
                (status, _now(), error_message, log_id),
            )
            if cursor.rowcount != 1:
                raise KeyError(f"processing log {log_id} does not exist")
            row = connection.execute("SELECT * FROM event_processing_logs WHERE id=?", (log_id,)).fetchone()
            return _record(row, ProcessingLog)

    def list_processing_logs(
        self, *, event_id: str | None = None, event_type: str | None = None,
        consumer_name: str | None = None, status: str | None = None,
        limit: int = 100, offset: int = 0,
    ) -> list[ProcessingLog]:
        filters, values = [], []
        for column, value in (("event_id", event_id), ("event_type", event_type),
                              ("consumer_name", consumer_name), ("status", status)):
            if value is not None:
                filters.append(f"{column}=?")
                values.append(value)
        where = " WHERE " + " AND ".join(filters) if filters else ""
        with self.database.connect() as connection:
            rows = connection.execute(
                f"SELECT * FROM event_processing_logs{where} ORDER BY id DESC LIMIT ? OFFSET ?",
                (*values, limit, offset),
            ).fetchall()
            return [_record(row, ProcessingLog) for row in rows]

    def was_processed(self, event_id: str, consumer_name: str) -> bool:
        with self.database.connect() as connection:
            return connection.execute(
                "SELECT 1 FROM processed_events WHERE event_id=? AND consumer_name=?",
                (event_id, consumer_name),
            ).fetchone() is not None

    def mark_processed(self, event_id: str, consumer_name: str) -> bool:
        with self.database.connect() as connection:
            cursor = connection.execute(
                "INSERT OR IGNORE INTO processed_events(event_id,consumer_name,processed_at,status) VALUES(?,?,?,?)",
                (event_id, consumer_name, _now(), "SUCCESS"),
            )
            return cursor.rowcount == 1

    def complete_processing_attempt(self, log_id: int, *, event_id: str, consumer_name: str) -> bool:
        """Atomically record a successful attempt and its idempotency key."""
        with self.database.connect() as connection:
            inserted = connection.execute(
                "INSERT OR IGNORE INTO processed_events(event_id,consumer_name,processed_at,status) VALUES(?,?,?,?)",
                (event_id, consumer_name, _now(), "SUCCESS"),
            ).rowcount == 1
            updated = connection.execute(
                "UPDATE event_processing_logs SET status='SUCCESS',processed_at=?,error_message=NULL WHERE id=?",
                (_now(), log_id),
            ).rowcount
            if updated != 1:
                raise KeyError(f"processing log {log_id} does not exist")
            return inserted

    def add_dead_letter(
        self, *, event_id: str, event_type: str, consumer_name: str,
        payload: dict[str, Any] | str, error_message: str, retry_count: int,
        status: str = "OPEN",
    ) -> DeadLetterEvent:
        raw_payload, _ = self._event_fields(payload)
        with self.database.connect() as connection:
            cursor = connection.execute(
                """INSERT INTO dead_letter_events
                   (event_id,event_type,consumer_name,payload,error_message,retry_count,failed_at,status)
                   VALUES (?,?,?,?,?,?,?,?)""",
                (event_id, event_type, consumer_name, raw_payload, error_message, retry_count, _now(), status),
            )
            row = connection.execute("SELECT * FROM dead_letter_events WHERE id=?", (cursor.lastrowid,)).fetchone()
            return _record(row, DeadLetterEvent)

    def list_dead_letters(self, *, limit: int = 100, offset: int = 0) -> list[DeadLetterEvent]:
        with self.database.connect() as connection:
            rows = connection.execute(
                "SELECT * FROM dead_letter_events ORDER BY id DESC LIMIT ? OFFSET ?", (limit, offset)
            ).fetchall()
            return [_record(row, DeadLetterEvent) for row in rows]

    def count_dead_letters(self) -> int:
        with self.database.connect() as connection:
            return connection.execute("SELECT COUNT(*) FROM dead_letter_events").fetchone()[0]

    def get_dead_letters(self, event_id: str) -> list[DeadLetterEvent]:
        with self.database.connect() as connection:
            rows = connection.execute(
                "SELECT * FROM dead_letter_events WHERE event_id=? ORDER BY id DESC", (event_id,)
            ).fetchall()
            return [_record(row, DeadLetterEvent) for row in rows]

    def processing_stats(self) -> dict[str, Any]:
        with self.database.connect() as connection:
            total = connection.execute("SELECT COUNT(*) FROM event_processing_logs").fetchone()[0]
            successful = connection.execute(
                "SELECT COUNT(*) FROM event_processing_logs WHERE status='SUCCESS'"
            ).fetchone()[0]
            failed = connection.execute(
                "SELECT COUNT(*) FROM event_processing_logs WHERE status='FAILED'"
            ).fetchone()[0]
            rows = connection.execute(
                "SELECT consumer_name, status, COUNT(*) AS count FROM event_processing_logs "
                "GROUP BY consumer_name, status ORDER BY consumer_name"
            ).fetchall()
        by_consumer: dict[str, dict[str, int]] = {}
        for row in rows:
            item = by_consumer.setdefault(row["consumer_name"], {"total": 0, "successful": 0, "failed": 0})
            item["total"] += row["count"]
            if row["status"] == "SUCCESS":
                item["successful"] += row["count"]
            elif row["status"] == "FAILED":
                item["failed"] += row["count"]
        return {"total_events_processed": total, "successful_processing_count": successful,
                "failed_processing_count": failed, "events_awaiting_processing": None,
                "consumer_statistics": by_consumer}

    def record_replay(
        self, *, event_id: str, replayed_by: str, replay_status: str, message: str | None = None,
    ) -> ReplayLog:
        with self.database.connect() as connection:
            cursor = connection.execute(
                "INSERT INTO event_replay_logs(event_id,replayed_by,replayed_at,replay_status,message) VALUES(?,?,?,?,?)",
                (event_id, replayed_by, _now(), replay_status, message),
            )
            row = connection.execute("SELECT * FROM event_replay_logs WHERE id=?", (cursor.lastrowid,)).fetchone()
            return _record(row, ReplayLog)

    def list_replay_logs(self, *, event_id: str | None = None, limit: int = 100, offset: int = 0) -> list[ReplayLog]:
        with self.database.connect() as connection:
            if event_id is None:
                rows = connection.execute("SELECT * FROM event_replay_logs ORDER BY id DESC LIMIT ? OFFSET ?", (limit, offset)).fetchall()
            else:
                rows = connection.execute("SELECT * FROM event_replay_logs WHERE event_id=? ORDER BY id DESC LIMIT ? OFFSET ?", (event_id, limit, offset)).fetchall()
            return [_record(row, ReplayLog) for row in rows]
