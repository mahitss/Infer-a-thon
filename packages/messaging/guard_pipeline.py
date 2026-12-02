"""Four-gate outbound: policy -> Guard -> approval -> mock send."""
from __future__ import annotations

import uuid

from .templates import verify_parity


class OutboundBlocked(Exception):
    pass


def prepare_outbound(*, draft: str, language: str, canonical_values: dict,
                     financial_commitment: bool, approval_valid: bool,
                     adapter, deterministic_policy_ok: bool = True) -> dict:
    if not deterministic_policy_ok:
        raise OutboundBlocked("POLICY_VALIDATION_FAILED")
    if not verify_parity(draft, canonical_values):
        raise OutboundBlocked("VALUE_PARITY_FAILED")
    guard = adapter.guard(draft)
    if guard.get("decision") != "PASS":
        raise OutboundBlocked("GUARD_" + str(guard.get("reason", "FAILED")))
    if financial_commitment and not approval_valid:
        raise OutboundBlocked("APPROVAL_REQUIRED")
    return {"message_id": "msg-" + uuid.uuid4().hex[:10], "text": draft, "language": language,
            "guard_result": guard, "guard_id": guard["guard_id"],
            "financial_commitment": financial_commitment, "mode": guard.get("mode")}
