"""Idempotent additive migrations for security state."""
from __future__ import annotations

MIGRATION_SQL = """
CREATE TABLE IF NOT EXISTS guard_receipt (
  receipt_id TEXT PRIMARY KEY,
  state TEXT NOT NULL CHECK(state IN ('ISSUED','CONSUMED','EXPIRED','REVOKED')),
  payload_digest TEXT NOT NULL,
  context_digest TEXT NOT NULL,
  model TEXT NOT NULL,
  mode TEXT NOT NULL,
  decision TEXT NOT NULL,
  verdict TEXT,
  order_id TEXT NOT NULL,
  order_version TEXT NOT NULL,
  issued_at TEXT NOT NULL,
  expires_at TEXT NOT NULL,
  consumed_at TEXT,
  data_json TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_guard_receipt_state ON guard_receipt(state, receipt_id);
CREATE TABLE IF NOT EXISTS security_event (
  event_id TEXT PRIMARY KEY,
  order_id TEXT NOT NULL,
  actor TEXT NOT NULL,
  action TEXT NOT NULL,
  detail TEXT,
  timestamp TEXT NOT NULL
);
"""


def migrate(database) -> None:
    with database.connect() as conn:
        conn.executescript(MIGRATION_SQL)
