"""Mock external APIs. No live side effects."""
from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Optional

from packages.domain.approvals import order_hash, validate_approval_record
from packages.domain.lifecycle import is_terminal
from packages.messaging.guard_receipt import GuardedMessage, GuardReceiptError, verify_guard_receipt
from packages.sie.modes import ExecutionMode


class MockOrderAPI:
    SIMULATED = True

    def execute(self, *, order: dict, approval: dict, idempotency_key: str,
                gateway, guard_decision: str, allow_test_decision: bool = False,
                now_dt: Optional[datetime] = None,
                expected_epoch: Optional[str] = None) -> dict:
        if guard_decision == "PASS":
            pass
        elif guard_decision == "TEST_ONLY_PASS" and allow_test_decision:
            pass
        else:
            raise PermissionError("authoritative guard PASS required")
        if not isinstance(idempotency_key, str) or not idempotency_key.strip():
            raise ValueError("idempotency_key must be a non-empty string")
        lc = order.get("lifecycle")
        if isinstance(lc, dict) and lc.get("state") in ("FAILED", "REJECTED"):
            raise PermissionError("cannot execute order in terminal state: " + str(lc.get("state")))
        approval_id = (approval or {}).get("approval_id")
        if not approval_id:
            raise PermissionError("valid approval required")
        recorded = gateway.read_approval(approval_id)
        eff_epoch = expected_epoch if expected_epoch is not None else getattr(gateway, "expected_approval_epoch", None)
        validate_approval_record(recorded, order, now_dt=now_dt, expected_epoch=eff_epoch)
        req_hash = order_hash(order)
        existing_key = gateway.find_mock_transaction_by_key(idempotency_key)
        if existing_key:
            if existing_key.get("order_id") != order["order_id"]:
                raise PermissionError("idempotency_key conflict: bound to a different order")
            if existing_key.get("order_hash") and existing_key.get("order_hash") != req_hash:
                raise PermissionError("idempotency_key conflict: payload mismatch")
            return existing_key
        txn = {"txn_id": "txn-" + uuid.uuid4().hex[:10], "order_id": order["order_id"],
               "idempotency_key": idempotency_key, "status": "EXECUTED_MOCK",
               "order_hash": req_hash, "approval_id": approval_id,
               "mode": "MOCK", "created_at": datetime.now(timezone.utc).isoformat(),
               "fixture_marker": "SYNTHETIC_TEST_DATA"}
        once = getattr(gateway, "write_mock_transaction_once", None)
        if once is not None:
            return once(txn, tool="execute_mock_order")
        gateway.write_mock_transaction(txn, tool="execute_mock_order")
        return txn


class MockMessaging:
    """Send only immutable, Guard-bound messages. No arbitrary dict is accepted."""

    SIMULATED = True

    def send(self, message: GuardedMessage, gateway, receipt_store=None,
             allow_test_sends: bool = False) -> dict:
        if not isinstance(message, GuardedMessage):
            raise GuardReceiptError("unguarded message rejected")
        mode = ExecutionMode(message.receipt.mode)
        # Re-verify the exact bytes at the moment of send.
        verify_guard_receipt(message.payload, message.receipt, mode=mode,
                             allow_test_sends=allow_test_sends)
        if receipt_store is not None:
            receipt_store.verify_consumed(message.receipt, message.payload, mode)
        else:
            from packages.messaging import ReceiptStore
            ReceiptStore(gateway.db).verify_consumed(message.receipt, message.payload, mode)
        envelope = {"message_id": "msg-" + uuid.uuid4().hex[:10],
                    "order_id": message.payload.order_id,
                    "language": message.payload.language,
                    "text": message.payload.text(),
                    "text_sha256": message.receipt.payload_digest,
                    "guard_id": message.receipt.receipt_id,
                    "guard_mode": message.receipt.mode,
                    "guard_authoritative": message.receipt.authoritative,
                    "mode": "MOCK"}
        gateway.write_outbox(envelope, tool="generate_order_receipt")
        return {"message_id": envelope["message_id"], "status": "QUEUED_MOCK",
                "mode": "MOCK", "guard_mode": envelope["guard_mode"]}
