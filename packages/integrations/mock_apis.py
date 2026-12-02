"""Mock order execution and messaging adapters with idempotency."""
from __future__ import annotations

import uuid
from datetime import datetime, timezone

from packages.domain.approvals import order_hash


class MockOrderAPI:
    SIMULATED = True

    def execute(self, *, order: dict, approval: dict, idempotency_key: str,
                gateway, guard_decision: str) -> dict:
        if guard_decision != "PASS":
            raise PermissionError("guard PASS required")
        if not gateway:
            raise ValueError("gateway required")
        approval_id = approval.get("approval_id")
        if not approval_id:
            raise PermissionError("valid approval required")
        recorded = gateway.read_approval(approval_id)
        if recorded["status"] != "APPROVED" or recorded["order_hash"] != order_hash(order):
            raise PermissionError("valid approval required")
        txn = {"txn_id": "txn-" + uuid.uuid4().hex[:10], "order_id": order["order_id"],
               "idempotency_key": idempotency_key, "status": "EXECUTED_MOCK",
               "order_hash": order_hash(order), "approval_id": approval["approval_id"],
               "mode": "MOCK", "created_at": datetime.now(timezone.utc).isoformat(),
               "fixture_marker": "SYNTHETIC_TEST_DATA"}
        gateway.write_mock_transaction(txn, tool="execute_mock_order")
        return txn


class MockMessaging:
    SIMULATED = True

    def send(self, envelope: dict, gateway) -> dict:
        if envelope.get("guard_result", {}).get("decision") != "PASS":
            raise PermissionError("no guard PASS")
        gateway.write_outbox(envelope, tool="generate_order_receipt")
        return {"message_id": envelope["message_id"], "status": "QUEUED_MOCK", "mode": "MOCK"}
