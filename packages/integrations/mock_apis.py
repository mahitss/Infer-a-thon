"""Mock external APIs. No live side effects."""
from __future__ import annotations

import uuid
from datetime import datetime, timezone

from packages.domain.approvals import order_hash
from packages.messaging.guard_receipt import GuardedMessage, GuardReceiptError, verify_guard_receipt
from packages.sie.modes import ExecutionMode


class MockOrderAPI:
    SIMULATED = True

    def execute(self, *, order: dict, approval: dict, idempotency_key: str,
                gateway, guard_decision: str, allow_test_decision: bool = False) -> dict:
        if guard_decision == "PASS":
            pass
        elif guard_decision == "TEST_ONLY_PASS" and allow_test_decision:
            pass
        else:
            raise PermissionError("authoritative guard PASS required")
        approval_id = approval.get("approval_id")
        if not approval_id:
            raise PermissionError("valid approval required")
        recorded = gateway.read_approval(approval_id)
        if recorded["status"] != "APPROVED" or recorded["order_hash"] != order_hash(order):
            raise PermissionError("valid approval required")
        existing = gateway.find_mock_transaction_by_key(idempotency_key)
        if existing:
            return existing
        txn = {"txn_id": "txn-" + uuid.uuid4().hex[:10], "order_id": order["order_id"],
               "idempotency_key": idempotency_key, "status": "EXECUTED_MOCK",
               "order_hash": order_hash(order), "approval_id": approval_id,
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
