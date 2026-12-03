"""SQLite schema and connection helpers for the prototype."""
from __future__ import annotations

import sqlite3
from pathlib import Path

SCHEMA = """
CREATE TABLE IF NOT EXISTS evidence_asset (
  evidence_id TEXT PRIMARY KEY, sha256 TEXT NOT NULL, mime TEXT, format TEXT,
  channel TEXT, storage_key TEXT, size_bytes INTEGER, metadata_json TEXT, acquired_at TEXT
);
CREATE TABLE IF NOT EXISTS orders (
  order_id TEXT PRIMARY KEY, customer_id TEXT, language TEXT, decision TEXT,
  transaction_status TEXT, lifecycle_state TEXT NOT NULL DEFAULT 'RECEIVED',
  canonical_json TEXT, created_at TEXT
);
CREATE TABLE IF NOT EXISTS order_version (
  version_id INTEGER PRIMARY KEY AUTOINCREMENT, order_id TEXT, digest TEXT, created_at TEXT
);
CREATE TABLE IF NOT EXISTS approval_record (
  approval_id TEXT PRIMARY KEY, order_id TEXT, order_hash TEXT, status TEXT,
  expires_at TEXT, revoked_at TEXT, actor TEXT, data_json TEXT
);
CREATE TABLE IF NOT EXISTS guard_result (
  guard_id TEXT PRIMARY KEY, order_id TEXT, verdict TEXT, reason TEXT, categories TEXT,
  model TEXT, mode TEXT, request_id TEXT, data_json TEXT, created_at TEXT
);
CREATE TABLE IF NOT EXISTS agent_run (
  run_id TEXT PRIMARY KEY, order_id TEXT, status TEXT, trace_json TEXT, created_at TEXT
);
CREATE TABLE IF NOT EXISTS mock_transaction (
  txn_id TEXT PRIMARY KEY, order_id TEXT UNIQUE, idempotency_key TEXT UNIQUE,
  order_hash TEXT, receipt_json TEXT, created_at TEXT
);
CREATE TABLE IF NOT EXISTS idempotency_ledger (
  idempotency_key TEXT PRIMARY KEY,
  order_id TEXT NOT NULL,
  order_hash TEXT NOT NULL,
  txn_id TEXT NOT NULL,
  created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS audit_event (
  event_id INTEGER PRIMARY KEY AUTOINCREMENT, order_id TEXT, actor TEXT, action TEXT,
  before_hash TEXT, after_hash TEXT, timestamp TEXT
);
CREATE TABLE IF NOT EXISTS outbox (
  message_id TEXT PRIMARY KEY, order_id TEXT, language TEXT, text TEXT, guard_id TEXT, created_at TEXT
);
"""


class _ClosingConnection:
    """Context manager that commits/rolls back and closes the SQLite connection."""

    def __init__(self, conn):
        self.conn = conn

    def __enter__(self):
        return self.conn

    def __exit__(self, exc_type, exc, tb):
        try:
            return self.conn.__exit__(exc_type, exc, tb)
        finally:
            self.conn.close()


class Database:
    def __init__(self, path):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)

    def connect(self):
        conn = sqlite3.connect(str(self.path), timeout=10)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys=ON")
        return _ClosingConnection(conn)

    def initialize(self) -> None:
        with self.connect() as conn:
            conn.executescript(SCHEMA)
        from packages.storage.migrations import migrate
        migrate(self)
