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
CREATE TABLE IF NOT EXISTS idempotency_ledger (
  idempotency_key TEXT PRIMARY KEY,
  order_id TEXT NOT NULL,
  order_hash TEXT NOT NULL,
  txn_id TEXT NOT NULL,
  created_at TEXT NOT NULL
);
CREATE TRIGGER IF NOT EXISTS trg_orders_no_terminal_update
BEFORE UPDATE ON orders
WHEN OLD.lifecycle_state IN ('COMPLETED', 'FAILED', 'REJECTED')
BEGIN
  SELECT RAISE(ABORT, 'cannot overwrite terminal order state');
END;
CREATE TRIGGER IF NOT EXISTS trg_orders_no_terminal_delete
BEFORE DELETE ON orders
WHEN OLD.lifecycle_state IN ('COMPLETED', 'FAILED', 'REJECTED')
BEGIN
  SELECT RAISE(ABORT, 'cannot delete terminal order state');
END;
"""


def migrate(database) -> None:
    with database.connect() as conn:
        order_cols = {r[1] for r in conn.execute("PRAGMA table_info(orders)").fetchall()}
        if "lifecycle_state" not in order_cols:
            conn.execute("ALTER TABLE orders ADD COLUMN lifecycle_state TEXT NOT NULL DEFAULT 'RECEIVED'")
            conn.execute(
                "UPDATE orders SET lifecycle_state = COALESCE(json_extract(canonical_json, '$.lifecycle.state'), 'RECEIVED')"
            )
        txn_cols = {r[1] for r in conn.execute("PRAGMA table_info(mock_transaction)").fetchall()}
        if "order_hash" not in txn_cols:
            conn.execute("ALTER TABLE mock_transaction ADD COLUMN order_hash TEXT")
        conn.executescript(MIGRATION_SQL)
