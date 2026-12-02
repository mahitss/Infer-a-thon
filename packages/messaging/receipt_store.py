"""Persistent, single-use Guard receipt lifecycle."""
from __future__ import annotations

import hashlib
import json
from datetime import datetime, timedelta, timezone

from packages.sie.modes import ExecutionMode

from .guard_receipt import GuardReceipt, GuardReceiptError, OutboundPayload, create_guard_receipt

RECEIPT_TTL_S = 300
STATES = {"ISSUED", "CONSUMED", "EXPIRED", "REVOKED"}


def context_digest(payload: OutboundPayload, mode: ExecutionMode, model: str) -> str:
    """Digest of execution context not already covered by payload digest."""
    h = hashlib.sha256()
    fields = (mode.value.encode(), model.encode("utf-8"),
              payload.order_id.encode("utf-8"), payload.order_version.encode("utf-8"))
    for field in fields:
        h.update(len(field).to_bytes(8, "big"))
        h.update(field)
    return h.hexdigest()


class ReceiptStore:
    """SQLite-backed receipt issuance and atomic single-use consumption."""

    def __init__(self, database, ttl_s: int = RECEIPT_TTL_S):
        self.db = database
        self.ttl_s = ttl_s

    def issue(self, payload: OutboundPayload, guard_result: dict, mode: ExecutionMode) -> GuardReceipt:
        receipt = create_guard_receipt(payload, guard_result, mode)
        data = receipt.to_dict()
        data.update({"state": "ISSUED", "order_id": payload.order_id,
                     "order_version": payload.order_version,
                     "context_digest": context_digest(payload, mode, receipt.model),
                     "expires_at": (datetime.now(timezone.utc) + timedelta(seconds=self.ttl_s)).isoformat()})
        with self.db.connect() as conn:
            conn.execute(
                "INSERT INTO guard_receipt(receipt_id,state,payload_digest,context_digest,model,mode,"
                "decision,verdict,order_id,order_version,issued_at,expires_at,consumed_at,data_json) "
                "VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                (receipt.receipt_id, "ISSUED", receipt.payload_digest, data["context_digest"],
                 receipt.model, receipt.mode, receipt.decision, receipt.verdict,
                 payload.order_id, payload.order_version, receipt.issued_at,
                 data["expires_at"], None, json.dumps(data, sort_keys=True)))
        return receipt

    def get(self, receipt_id: str) -> dict:
        with self.db.connect() as conn:
            row = conn.execute("SELECT * FROM guard_receipt WHERE receipt_id=?", (receipt_id,)).fetchone()
        if not row:
            raise GuardReceiptError("UNKNOWN_RECEIPT")
        data = dict(row)
        data["data"] = json.loads(data.pop("data_json"))
        return data

    def consume(self, receipt: GuardReceipt, payload: OutboundPayload, mode: ExecutionMode) -> None:
        """Atomically mark an ISSUED receipt CONSUMED. Exactly one row must change."""
        ctx = context_digest(payload, mode, receipt.model)
        with self.db.connect() as conn:
            conn.execute("BEGIN IMMEDIATE")
            result = conn.execute(
                "UPDATE guard_receipt SET state='CONSUMED', consumed_at=? "
                "WHERE receipt_id=? AND state='ISSUED' AND payload_digest=? AND context_digest=? "
                "AND expires_at > ?",
                (datetime.now(timezone.utc).isoformat(), receipt.receipt_id,
                 receipt.payload_digest, ctx, datetime.now(timezone.utc).isoformat()))
            if result.rowcount != 1:
                raise GuardReceiptError("RECEIPT_NOT_CONSUMABLE")
        self._audit(receipt.receipt_id, "CONSUME_OK" if True else "CONSUME_FAIL", payload.order_id)

    def _audit(self, receipt_id: str, action: str, order_id: str) -> None:
        with self.db.connect() as conn:
            conn.execute(
                "INSERT INTO security_event(event_id,order_id,actor,action,detail,timestamp) "
                "VALUES (lower(hex(randomblob(8))),?,?,?,?,?)",
                (order_id, "guard_pipeline", action, receipt_id,
                 datetime.now(timezone.utc).isoformat()))

    def revoke(self, receipt_id: str) -> None:
        with self.db.connect() as conn:
            conn.execute("UPDATE guard_receipt SET state='REVOKED' WHERE receipt_id=? AND state='ISSUED'",
                         (receipt_id,))
        self._audit(receipt_id, "REVOKE", "")

    def verify_consumed(self, receipt: GuardReceipt, payload: OutboundPayload, mode: ExecutionMode) -> None:
        row = self.get(receipt.receipt_id)
        if row["state"] != "CONSUMED":
            raise GuardReceiptError("RECEIPT_NOT_CONSUMED")
        if row["payload_digest"] != payload.digest():
            raise GuardReceiptError("RECEIPT_PAYLOAD_MISMATCH")
        if row["context_digest"] != context_digest(payload, mode, receipt.model):
            raise GuardReceiptError("RECEIPT_CONTEXT_MISMATCH")
