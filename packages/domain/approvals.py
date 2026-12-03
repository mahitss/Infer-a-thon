"""Human approval service. Guard PASS is never an approval."""
from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone
from typing import Optional

STATUSES = {"PENDING", "APPROVED", "REJECTED", "REVOKED", "EXPIRED"}


def order_hash(order: dict) -> str:
    payload = json.dumps(order, sort_keys=True, ensure_ascii=False).encode("utf-8")
    return hashlib.sha256(payload).hexdigest()


class ApprovalService:
    def __init__(self, store: Optional[dict] = None):
        self.store = store if store is not None else {}

    def request(self, approval_id: str, order_id: str, canonical_order: dict,
                approver_role: str = "REVIEWER", ttl_hours: int = 24) -> dict:
        digest = order_hash(canonical_order)
        record = {"approval_id": approval_id, "order_id": order_id, "order_hash": digest,
                  "approver_role": approver_role, "status": "PENDING",
                  "requested_at": datetime.now(timezone.utc).isoformat(),
                  "expires_at": datetime.fromtimestamp(
                      datetime.now(timezone.utc).timestamp() + ttl_hours * 3600,
                      tz=timezone.utc).isoformat(),
                  "revoked_at": None, "policy_version": "1.0"}
        self.store[approval_id] = record
        return dict(record)

    def approve(self, approval_id: str, actor: str) -> dict:
        record = self.store.get(approval_id)
        if not record:
            raise KeyError("approval not found")
        if record["status"] != "PENDING":
            raise ValueError("approval not pending")
        record["status"] = "APPROVED"
        record["approved_by"] = actor
        record["approved_at"] = datetime.now(timezone.utc).isoformat()
        return dict(record)

    def reject(self, approval_id: str, actor: str, reason: str) -> dict:
        record = self.store.get(approval_id)
        if not record:
            raise KeyError("approval not found")
        record["status"] = "REJECTED"
        record["rejected_by"] = actor
        record["reject_reason"] = reason
        return dict(record)

    def revoke(self, approval_id: str, actor: str) -> dict:
        record = self.store.get(approval_id)
        if not record:
            raise KeyError("approval not found")
        record["status"] = "REVOKED"
        record["revoked_at"] = datetime.now(timezone.utc).isoformat()
        record["revoked_by"] = actor
        return dict(record)

    def is_valid(self, approval_id: str, canonical_order: dict) -> bool:
        record = self.store.get(approval_id)
        if not record or record["status"] != "APPROVED" or record.get("revoked_at"):
            return False
        if record["order_hash"] != order_hash(canonical_order):
            return False
        try:
            expiry = datetime.fromisoformat(record["expires_at"])
        except (ValueError, KeyError):
            return False
        return expiry > datetime.now(timezone.utc)

    def get(self, approval_id: str) -> dict:
        if approval_id not in self.store:
            raise KeyError("approval not found")
        return dict(self.store[approval_id])
