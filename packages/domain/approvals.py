"""Human approval service and central validation. Guard PASS is never an approval."""
from __future__ import annotations

import hashlib
import json
import uuid
from datetime import datetime, timezone
from typing import Optional

STATUSES = {"PENDING", "APPROVED", "REJECTED", "REVOKED", "EXPIRED"}
DISALLOWED_ACTOR_PREFIXES = ("agent", "system", "llm", "bot", "auto")


def order_hash(order: dict) -> str:
    payload = json.dumps(order, sort_keys=True, ensure_ascii=False).encode("utf-8")
    return hashlib.sha256(payload).hexdigest()


def commercial_projection(order: dict) -> dict:
    """Canonical commercial payload binding order identity, items, customer, and total."""
    return {
        "order_id": order.get("order_id"),
        "customer_id": order.get("customer_id"),
        "language": order.get("language"),
        "decision": order.get("decision"),
        "items": order.get("items", []),
        "total": order.get("total"),
    }


def _assert_human_actor(actor: str) -> str:
    cleaned = str(actor or "").strip()
    if not cleaned:
        raise PermissionError("human approver actor is required")
    low = cleaned.lower()
    if any(low == p or low.startswith(p + ":") or low.startswith(p + "-") for p in DISALLOWED_ACTOR_PREFIXES):
        raise PermissionError("non-human actor cannot authorize approvals: " + cleaned)
    return cleaned


def verify_bound_order_integrity(order: dict) -> dict:
    """Verify nested approval_requirement.bound_order has not diverged from outer order fields."""
    req = order.get("approval_requirement")
    if isinstance(req, dict) and isinstance(req.get("bound_order"), dict):
        bound = req["bound_order"]
        if "items" in order and "items" in bound and bound.get("items") != order.get("items"):
            raise PermissionError("bound order items mismatch outer canonical order")
        if "total" in order and "total" in bound and bound.get("total") != order.get("total"):
            raise PermissionError("bound order total mismatch outer canonical order")
        for key in ("order_id", "customer_id", "language", "decision"):
            if key in bound and key in order and bound.get(key) != order.get(key):
                raise PermissionError(f"bound order {key} mismatch outer canonical order")
        return bound
    return order


def validate_approval_record(record: dict, order: dict, *,
                             now_dt: Optional[datetime] = None,
                             expected_epoch: Optional[str] = None) -> None:
    """Authoritative central approval validator shared by HTTP and execution layers."""
    if not isinstance(record, dict) or not record.get("approval_id"):
        raise PermissionError("valid approval required")
    if record.get("status") != "APPROVED" or record.get("revoked_at"):
        raise PermissionError("valid approval required")
    if record.get("order_id") != order.get("order_id"):
        raise PermissionError("approval order_id mismatch")
    if expected_epoch is not None and record.get("authority_epoch") != expected_epoch:
        raise PermissionError("approval authority epoch mismatch or stale across restart")
    try:
        expiry = datetime.fromisoformat(record["expires_at"])
    except (ValueError, KeyError, TypeError) as exc:
        raise PermissionError("invalid approval expiry") from exc
    current = now_dt if now_dt is not None else datetime.now(timezone.utc)
    if expiry <= current:
        raise PermissionError("approval expired")
    target = verify_bound_order_integrity(order)
    recorded_hash = record.get("order_hash")
    if recorded_hash != order_hash(target) and recorded_hash != order_hash(commercial_projection(order)):
        raise PermissionError("approval payload digest mismatch")
    if target is not order and recorded_hash != order_hash(target):
        raise PermissionError("approval payload digest mismatch")


class ApprovalService:
    def __init__(self, store: Optional[dict] = None, authority_epoch: Optional[str] = None):
        self.store = store if store is not None else {}
        self.authority_epoch = authority_epoch or uuid.uuid4().hex[:12]

    def request(self, approval_id: str, order_id: str, canonical_order: dict,
                approver_role: str = "REVIEWER", ttl_hours: int = 24,
                now_dt: Optional[datetime] = None) -> dict:
        digest = order_hash(canonical_order)
        base_now = now_dt if now_dt is not None else datetime.now(timezone.utc)
        record = {"approval_id": approval_id, "order_id": order_id, "order_hash": digest,
                  "approver_role": approver_role, "status": "PENDING",
                  "requested_at": base_now.isoformat(),
                  "expires_at": datetime.fromtimestamp(
                      base_now.timestamp() + ttl_hours * 3600,
                      tz=timezone.utc).isoformat(),
                  "revoked_at": None, "actor": None,
                  "authority_epoch": self.authority_epoch, "policy_version": "1.1"}
        self.store[approval_id] = record
        return dict(record)

    def approve(self, approval_id: str, actor: str, *, now_dt: Optional[datetime] = None) -> dict:
        human = _assert_human_actor(actor)
        record = self.store.get(approval_id)
        if not record:
            raise KeyError("approval not found")
        if record["status"] != "PENDING":
            raise ValueError("approval not pending")
        base_now = now_dt if now_dt is not None else datetime.now(timezone.utc)
        try:
            if datetime.fromisoformat(record["expires_at"]) <= base_now:
                record["status"] = "EXPIRED"
                raise ValueError("approval expired")
        except (ValueError, KeyError) as exc:
            if "expired" in str(exc):
                raise
            raise ValueError("invalid approval expiry") from exc
        record["status"] = "APPROVED"
        record["actor"] = human
        record["approved_by"] = human
        record["approved_at"] = base_now.isoformat()
        return dict(record)

    def reject(self, approval_id: str, actor: str, reason: str,
               *, now_dt: Optional[datetime] = None) -> dict:
        human = _assert_human_actor(actor)
        record = self.store.get(approval_id)
        if not record:
            raise KeyError("approval not found")
        if record["status"] not in ("PENDING", "APPROVED"):
            raise ValueError("cannot reject approval in state: " + record["status"])
        base_now = now_dt if now_dt is not None else datetime.now(timezone.utc)
        record["status"] = "REJECTED"
        record["actor"] = human
        record["rejected_by"] = human
        record["rejected_at"] = base_now.isoformat()
        record["reject_reason"] = reason
        return dict(record)

    def revoke(self, approval_id: str, actor: str, *, now_dt: Optional[datetime] = None) -> dict:
        human = _assert_human_actor(actor)
        record = self.store.get(approval_id)
        if not record:
            raise KeyError("approval not found")
        if record["status"] not in ("PENDING", "APPROVED"):
            raise ValueError("cannot revoke approval in state: " + record["status"])
        base_now = now_dt if now_dt is not None else datetime.now(timezone.utc)
        record["status"] = "REVOKED"
        record["actor"] = human
        record["revoked_at"] = base_now.isoformat()
        record["revoked_by"] = human
        return dict(record)

    def is_valid(self, approval_id: str, canonical_order: dict,
                 *, now_dt: Optional[datetime] = None) -> bool:
        record = self.store.get(approval_id)
        if not record:
            return False
        try:
            validate_approval_record(record, canonical_order, now_dt=now_dt,
                                     expected_epoch=self.authority_epoch)
            return True
        except PermissionError:
            return False

    def get(self, approval_id: str) -> dict:
        if approval_id not in self.store:
            raise KeyError("approval not found")
        return dict(self.store[approval_id])
