"""SQLite connection and schema setup."""

from __future__ import annotations

import sqlite3
from pathlib import Path


SCHEMA = """
CREATE TABLE IF NOT EXISTS event_processing_logs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    event_id TEXT NOT NULL,
    event_type TEXT NOT NULL,
    consumer_name TEXT NOT NULL,
    queue_name TEXT NOT NULL,
    status TEXT NOT NULL,
    attempt_number INTEGER NOT NULL CHECK (attempt_number > 0),
    received_at TEXT NOT NULL,
    processed_at TEXT,
    error_message TEXT
);
CREATE INDEX IF NOT EXISTS ix_processing_event_id ON event_processing_logs(event_id);
CREATE INDEX IF NOT EXISTS ix_processing_consumer_status ON event_processing_logs(consumer_name, status);

CREATE TABLE IF NOT EXISTS event_archive (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    event_id TEXT NOT NULL UNIQUE,
    event_type TEXT NOT NULL,
    schema_version TEXT,
    source TEXT,
    original_timestamp TEXT,
    payload TEXT NOT NULL,
    archived_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS processed_events (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    event_id TEXT NOT NULL,
    consumer_name TEXT NOT NULL,
    processed_at TEXT NOT NULL,
    status TEXT NOT NULL,
    UNIQUE(event_id, consumer_name)
);

CREATE TABLE IF NOT EXISTS dead_letter_events (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    event_id TEXT NOT NULL,
    event_type TEXT NOT NULL,
    consumer_name TEXT NOT NULL,
    payload TEXT NOT NULL,
    error_message TEXT NOT NULL,
    retry_count INTEGER NOT NULL CHECK (retry_count >= 0),
    failed_at TEXT NOT NULL,
    status TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS ix_dlq_event_id ON dead_letter_events(event_id);

CREATE TABLE IF NOT EXISTS event_replay_logs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    event_id TEXT NOT NULL,
    replayed_by TEXT NOT NULL,
    replayed_at TEXT NOT NULL,
    replay_status TEXT NOT NULL,
    message TEXT
);
CREATE INDEX IF NOT EXISTS ix_replay_event_id ON event_replay_logs(event_id);

CREATE TABLE IF NOT EXISTS event_validation_logs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    event_id TEXT,
    event_type TEXT,
    schema_version TEXT,
    status TEXT NOT NULL,
    errors TEXT NOT NULL,
    received_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS ix_validation_event_id ON event_validation_logs(event_id);

CREATE TABLE IF NOT EXISTS app_users (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    email TEXT NOT NULL UNIQUE COLLATE NOCASE,
    password_hash TEXT NOT NULL,
    role TEXT NOT NULL CHECK (role IN ('producer','consumer','administrator')),
    assigned_consumer TEXT,
    active INTEGER NOT NULL DEFAULT 1,
    created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS ix_users_role ON app_users(role);

CREATE TABLE IF NOT EXISTS event_owners (
    event_id TEXT NOT NULL,
    user_id INTEGER NOT NULL REFERENCES app_users(id),
    PRIMARY KEY(event_id, user_id)
);
CREATE INDEX IF NOT EXISTS ix_event_owners_user ON event_owners(user_id, event_id);
"""


class Database:
    """Creates short-lived SQLite connections and initializes the schema."""

    def __init__(self, path: str | Path | None = None) -> None:
        project_root = Path(__file__).resolve().parents[2]
        self.path = Path(path) if path is not None else project_root / "data" / "event_mesh.db"
        if str(self.path) != ":memory:":
            self.path.parent.mkdir(parents=True, exist_ok=True)
        self.initialize()

    def connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(str(self.path), timeout=10)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys = ON")
        return connection

    def initialize(self) -> None:
        with self.connect() as connection:
            connection.executescript(SCHEMA)
