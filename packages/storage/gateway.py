"""Allowlisted deterministic write gateway. The agent cannot write directly."""
from __future__ import annotations

import json
import sqlite3
from datetime import datetime, timezone

from packages.domain.lifecycle import STATES, LifecycleError, is_terminal, validate_transition

from .database import Database

ALLOWED_TOOLS = frozenset({
    "receive_order_input", "create_clarification_request", "request_human_approval",
    "execute_mock_order", "generate_order_receipt", "guard_outgoing_message",
})


def now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%f+00:00")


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

    def _write_order_in_conn(self, conn: sqlite3.Connection, order: dict, ts: str) -> None:
        lc = order.get("lifecycle")
        new_state = lc.get("state") if isinstance(lc, dict) else None
        if new_state not in STATES:
            raise LifecycleError("order missing valid lifecycle.state: " + repr(new_state))
        existing = conn.execute(
            "SELECT lifecycle_state, canonical_json FROM orders WHERE order_id=?",
            (order["order_id"],),
        ).fetchone()
        if existing:
            cur_state = existing["lifecycle_state"]
            if cur_state not in STATES and existing["canonical_json"]:
                try:
                    cur_state = (json.loads(existing["canonical_json"]).get("lifecycle") or {}).get("state")
                except Exception:
                    cur_state = None
            if cur_state and is_terminal(cur_state):
                raise LifecycleError("cannot overwrite terminal order state: " + cur_state)
            if cur_state and new_state != cur_state:
                history = lc.get("history") or []
                if cur_state in history:
                    idx = history.index(cur_state)
                    step = cur_state
                    for nxt in history[idx + 1:]:
                        validate_transition(step, nxt)
                        step = nxt
                    if step != new_state:
                        raise LifecycleError(f"lifecycle history ends at {step!r}, not {new_state!r}")
                else:
                    validate_transition(cur_state, new_state)
            conn.execute(
                "UPDATE orders SET customer_id=?, language=?, decision=?, transaction_status=?, "
                "lifecycle_state=?, canonical_json=?, created_at=? WHERE order_id=?",
                (order.get("customer_id"), order.get("language"), order.get("decision"),
                 order.get("transaction_status"), new_state, json.dumps(order, sort_keys=True),
                 ts, order["order_id"]),
            )
        else:
            history = lc.get("history") or []
            if history:
                from packages.domain.lifecycle import advance
                chk = []
                for step in history:
                    chk = advance(chk, step)
                if chk[-1] != new_state:
                    raise LifecycleError(f"lifecycle history ends at {chk[-1]!r}, not {new_state!r}")
            conn.execute(
                "INSERT INTO orders(order_id,customer_id,language,decision,transaction_status,"
                "lifecycle_state,canonical_json,created_at) VALUES (?,?,?,?,?,?,?,?)",
                (order["order_id"], order.get("customer_id"), order.get("language"),
                 order.get("decision"), order.get("transaction_status"), new_state,
                 json.dumps(order, sort_keys=True), ts),
            )
        conn.execute(
            "INSERT INTO order_version(order_id,digest,created_at) VALUES (?,?,?)",
            (order["order_id"], order.get("digest", ""), ts),
        )

    def save_order(self, order: dict, tool: str = "create_clarification_request") -> None:
        self._check(tool)
        ts = now()
        with self.db.connect() as conn:
            conn.execute("BEGIN IMMEDIATE")
            self._write_order_in_conn(conn, order, ts)

    def save_human_decision_atomic(self, *, order: dict, approval: dict | None,
                                   audit_event: dict,
                                   tool: str = "request_human_approval") -> None:
        """Atomically persist approval record, validated order lifecycle transition, version, and audit event."""
        self._check(tool)
        ts = now()
        with self.db.connect() as conn:
            conn.execute("BEGIN IMMEDIATE")
            if approval is not None:
                actor = (approval.get("actor") or approval.get("approved_by")
                         or approval.get("rejected_by") or approval.get("revoked_by"))
                conn.execute(
                    "INSERT OR REPLACE INTO approval_record VALUES (?,?,?,?,?,?,?,?)",
                    (approval["approval_id"], approval["order_id"], approval["order_hash"],
                     approval["status"], approval.get("expires_at"), approval.get("revoked_at"),
                     actor, json.dumps(approval, sort_keys=True)),
                )
            self._write_order_in_conn(conn, order, ts)
            conn.execute(
                "INSERT INTO audit_event(order_id,actor,action,before_hash,after_hash,timestamp) VALUES (?,?,?,?,?,?)",
                (audit_event["order_id"], audit_event["actor"], audit_event["action"],
                 audit_event["before_hash"], audit_event["after_hash"], audit_event["timestamp"]),
            )

    def commit_execution_atomic(self, *, order: dict, txn: dict, audit_event: dict,
                                approval: dict | None = None,
                                tool: str = "execute_mock_order") -> dict:
        """Atomically persist mock transaction, idempotency binding, order COMPLETED state, version, and audit event."""
        self._check(tool)
        ts = now()
        with self.db.connect() as conn:
            conn.execute("BEGIN IMMEDIATE")
            txn = self._insert_mock_txn_in_conn(conn, txn, ts)
            if approval is not None:
                actor = approval.get("actor") or approval.get("approved_by")
                conn.execute(
                    "UPDATE approval_record SET status=?, actor=?, data_json=? WHERE approval_id=?",
                    (approval["status"], actor, json.dumps(approval, sort_keys=True),
                     approval["approval_id"]),
                )
            self._write_order_in_conn(conn, order, ts)
            conn.execute(
                "INSERT INTO audit_event(order_id,actor,action,before_hash,after_hash,timestamp) VALUES (?,?,?,?,?,?)",
                (audit_event["order_id"], audit_event["actor"], audit_event["action"],
                 audit_event["before_hash"], audit_event["after_hash"], audit_event["timestamp"]),
            )
            return txn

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
        actor = (record.get("actor") or record.get("approved_by")
                 or record.get("rejected_by") or record.get("revoked_by"))
        with self.db.connect() as conn:
            conn.execute("INSERT OR REPLACE INTO approval_record VALUES (?,?,?,?,?,?,?,?)",
                         (record["approval_id"], record["order_id"], record["order_hash"],
                          record["status"], record.get("expires_at"), record.get("revoked_at"),
                          actor, json.dumps(record, sort_keys=True)))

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

    def _insert_mock_txn_in_conn(self, conn: sqlite3.Connection, txn: dict, ts: str) -> dict:
        key = txn["idempotency_key"]
        oid = txn["order_id"]
        ohash = txn.get("order_hash", "")
        by_key = conn.execute(
            "SELECT order_id, order_hash, receipt_json FROM mock_transaction WHERE idempotency_key=?",
            (key,),
        ).fetchone()
        if by_key:
            existing = json.loads(by_key["receipt_json"])
            if by_key["order_id"] != oid or existing.get("order_id") != oid:
                raise PermissionError("idempotency_key conflict: bound to a different order")
            ex_hash = by_key["order_hash"] or existing.get("order_hash", "")
            if ex_hash and ohash and ex_hash != ohash:
                raise PermissionError("idempotency_key conflict: payload mismatch")
            return existing
        by_ledger = conn.execute(
            "SELECT order_id, order_hash FROM idempotency_ledger WHERE idempotency_key=?",
            (key,),
        ).fetchone()
        if by_ledger:
            if by_ledger["order_id"] != oid:
                raise PermissionError("idempotency_key conflict: bound to a different order")
            if ohash and by_ledger["order_hash"] != ohash:
                raise PermissionError("idempotency_key conflict: payload mismatch")
        by_order = conn.execute(
            "SELECT order_hash, receipt_json FROM mock_transaction WHERE order_id=? ORDER BY created_at LIMIT 1",
            (oid,),
        ).fetchone()
        if by_order:
            existing = json.loads(by_order["receipt_json"])
            ex_hash = by_order["order_hash"] or existing.get("order_hash", "")
            if ex_hash and ohash and ex_hash != ohash:
                raise PermissionError("order already executed with a different payload")
            return existing
        conn.execute(
            "INSERT INTO mock_transaction(txn_id,order_id,idempotency_key,order_hash,receipt_json,created_at) "
            "VALUES (?,?,?,?,?,?)",
            (txn["txn_id"], oid, key, ohash, json.dumps(txn, sort_keys=True), ts),
        )
        conn.execute(
            "INSERT INTO idempotency_ledger(idempotency_key,order_id,order_hash,txn_id,created_at) "
            "VALUES (?,?,?,?,?)",
            (key, oid, ohash, txn["txn_id"], ts),
        )
        return txn

    def write_mock_transaction(self, txn: dict, tool: str = "execute_mock_order") -> None:
        self._check(tool)
        ts = now()
        with self.db.connect() as conn:
            conn.execute("BEGIN IMMEDIATE")
            self._insert_mock_txn_in_conn(conn, txn, ts)

    def write_mock_transaction_once(self, txn: dict, tool: str = "execute_mock_order") -> dict:
        """Atomically enforce per-order single execution and cross-order idempotency key isolation."""
        self._check(tool)
        ts = now()
        with self.db.connect() as conn:
            conn.execute("BEGIN IMMEDIATE")
            return self._insert_mock_txn_in_conn(conn, txn, ts)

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
        guard_id = message.get("guard_id")
        if not guard_id:
            raise PermissionError("unguarded outbox write rejected: missing guard_id")
        with self.db.connect() as conn:
            row = conn.execute(
                "SELECT state, order_id FROM guard_receipt WHERE receipt_id=?",
                (guard_id,),
            ).fetchone()
            if not row or row["state"] != "CONSUMED":
                raise PermissionError("unguarded outbox write rejected: receipt not consumed")
            if row["order_id"] != message.get("order_id"):
                raise PermissionError("unguarded outbox write rejected: receipt order_id mismatch")
            conn.execute("INSERT OR REPLACE INTO outbox VALUES (?,?,?,?,?,?)",
                         (message["message_id"], message["order_id"], message["language"],
                          message["text"], guard_id, now()))
