"""Allowlisted deterministic write gateway. The agent cannot write directly."""
from __future__ import annotations

import json
from datetime import datetime, timezone

from .database import Database

ALLOWED_TOOLS = frozenset({
    "receive_order_input", "create_clarification_request", "request_human_approval",
    "execute_mock_order", "generate_order_receipt", "guard_outgoing_message",
})


def now() -> str:
    return datetime.now(timezone.utc).isoformat()


class ToolGateway:
    def __init__(self, database: Database, require_allowlist: bool = True):
        self.db = database
        self.require_allowlist = require_allowlist

    def _check(self, tool: str) -> None:
        if self.require_allowlist and tool not in ALLOWED_TOOLS:
            raise PermissionError("tool not allowed to write: " + tool)

    def create_evidence(self, asset: dict, tool: str = "receive_order_input") -> None:
        self._check(tool)
        with self.db.connect() as conn:
            conn.execute("INSERT OR REPLACE INTO evidence_asset VALUES (?,?,?,?,?,?,?,?,?)",
                         (asset["evidence_id"], asset["sha256"], asset.get("mime"),
                          asset.get("format"), asset.get("channel"), asset.get("storage_key"),
                          asset.get("size_bytes"), json.dumps(asset.get("metadata", {})), now()))

    def get_evidence(self, evidence_id: str) -> dict:
        with self.db.connect() as conn:
            row = conn.execute("SELECT * FROM evidence_asset WHERE evidence_id=?", (evidence_id,)).fetchone()
        if not row:
            raise KeyError("evidence not found")
        result = dict(row)
        result["metadata"] = json.loads(result.pop("metadata_json") or "{}")
        return result

    def save_order(self, order: dict, tool: str = "create_clarification_request") -> None:
        self._check(tool)
        with self.db.connect() as conn:
            conn.execute("INSERT OR REPLACE INTO orders VALUES (?,?,?,?,?,?,?)",
                         (order["order_id"], order.get("customer_id"), order.get("language"),
                          order.get("decision"), order.get("transaction_status"),
                          json.dumps(order, sort_keys=True), now()))
            conn.execute("INSERT INTO order_version(order_id,digest,created_at) VALUES (?,?,?)",
                         (order["order_id"], order.get("digest", ""), now()))

    def get_order(self, order_id: str) -> dict:
        with self.db.connect() as conn:
            row = conn.execute("SELECT canonical_json FROM orders WHERE order_id=?", (order_id,)).fetchone()
        if not row:
            raise KeyError("order not found")
        return json.loads(row[0])

    def save_guard_result(self, order_id: str, result: dict, tool: str = "guard_outgoing_message") -> None:
        self._check(tool)
        with self.db.connect() as conn:
            conn.execute("INSERT OR REPLACE INTO guard_result VALUES (?,?,?,?,?,?,?,?,?,?)",
                         (result["guard_id"], order_id, result.get("verdict"), result.get("reason"),
                          json.dumps(result.get("categories", [])), result.get("model"),
                          result.get("mode"), result.get("request_id"),
                          json.dumps(result, sort_keys=True), now()))

    def save_approval(self, record: dict, tool: str = "request_human_approval") -> None:
        self._check(tool)
        with self.db.connect() as conn:
            conn.execute("INSERT OR REPLACE INTO approval_record VALUES (?,?,?,?,?,?,?,?)",
                         (record["approval_id"], record["order_id"], record["order_hash"],
                          record["status"], record.get("expires_at"), record.get("revoked_at"),
                          record.get("actor"), json.dumps(record, sort_keys=True)))

    def update_approval(self, record: dict, tool: str = "request_human_approval") -> None:
        self.save_approval(record, tool)

    def read_approval(self, approval_id: str) -> dict:
        with self.db.connect() as conn:
            row = conn.execute("SELECT data_json FROM approval_record WHERE approval_id=?",
                               (approval_id,)).fetchone()
        if not row:
            raise KeyError("approval not found")
        return json.loads(row[0])

    def save_run(self, run_id: str, order_id: str, status: str, trace: list) -> None:
        with self.db.connect() as conn:
            conn.execute("INSERT OR REPLACE INTO agent_run VALUES (?,?,?,?,?)",
                         (run_id, order_id, status, json.dumps(trace, ensure_ascii=False), now()))

    def get_run(self, run_id: str) -> dict:
        with self.db.connect() as conn:
            row = conn.execute("SELECT * FROM agent_run WHERE run_id=?", (run_id,)).fetchone()
        if not row:
            raise KeyError("run not found")
        return {"run_id": row[0], "order_id": row[1], "status": row[2],
                "trace": json.loads(row[3])}

    def audit(self, event: dict, tool: str = "request_human_approval") -> None:
        self._check(tool)
        with self.db.connect() as conn:
            conn.execute("INSERT INTO audit_event(order_id,actor,action,before_hash,after_hash,timestamp) VALUES (?,?,?,?,?,?)",
                         (event["order_id"], event["actor"], event["action"],
                          event["before_hash"], event["after_hash"], event["timestamp"]))

    def write_mock_transaction(self, txn: dict, tool: str = "execute_mock_order") -> None:
        self._check(tool)
        with self.db.connect() as conn:
            conn.execute("INSERT INTO mock_transaction VALUES (?,?,?,?,?)",
                         (txn["txn_id"], txn["order_id"], txn["idempotency_key"],
                          json.dumps(txn, sort_keys=True), now()))

    def write_mock_transaction_once(self, txn: dict, tool: str = "execute_mock_order") -> dict:
        """Atomically allow at most one mock transaction per order.

        Returns the already-recorded transaction when either the idempotency key
        or the order id has been used before. A write lock serializes concurrent
        attempts so the same order can never be executed twice.
        """
        self._check(tool)
        with self.db.connect() as conn:
            conn.execute("BEGIN IMMEDIATE")
            existing = conn.execute(
                "SELECT receipt_json FROM mock_transaction "
                "WHERE order_id=? OR idempotency_key=? ORDER BY created_at LIMIT 1",
                (txn["order_id"], txn["idempotency_key"])).fetchone()
            if existing:
                return json.loads(existing[0])
            conn.execute("INSERT INTO mock_transaction VALUES (?,?,?,?,?)",
                         (txn["txn_id"], txn["order_id"], txn["idempotency_key"],
                          json.dumps(txn, sort_keys=True), now()))
        return txn

    def get_mock_transaction(self, order_id: str) -> dict:
        with self.db.connect() as conn:
            row = conn.execute("SELECT receipt_json FROM mock_transaction WHERE order_id=?",
                               (order_id,)).fetchone()
        if not row:
            raise KeyError("transaction not found")
        return json.loads(row[0])

    def find_mock_transaction_by_key(self, idempotency_key: str) -> dict:
        with self.db.connect() as conn:
            row = conn.execute("SELECT receipt_json FROM mock_transaction WHERE idempotency_key=?",
                               (idempotency_key,)).fetchone()
        return json.loads(row[0]) if row else {}

    def write_outbox(self, message: dict, tool: str = "generate_order_receipt") -> None:
        self._check(tool)
        with self.db.connect() as conn:
            conn.execute("INSERT OR REPLACE INTO outbox VALUES (?,?,?,?,?,?)",
                         (message["message_id"], message["order_id"], message["language"],
                          message["text"], message.get("guard_id"), now()))
