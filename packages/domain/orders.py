"""Canonical transaction JSON builder."""
from __future__ import annotations

from typing import Optional

from .approvals import order_hash

SCHEMA_VERSION = "1.0"


def build_canonical_order(*, order_id: str, customer_id: Optional[str], language: str,
                          source_references: list, items: list, decision: dict,
                          reasons: list, clarification_requirements: list,
                          approval_requirement: dict, outgoing_message: dict,
                          guard_result: dict, transaction_status: str,
                          audit_trace: list, agent_trace: Optional[list] = None) -> dict:
    payload = {
        "schema_version": SCHEMA_VERSION,
        "order_id": order_id,
        "customer_id": customer_id,
        "language": language,
        "source_references": source_references,
        "items": items,
        "decision": decision.get("decision") if isinstance(decision, dict) else str(decision),
        "rule_codes": decision.get("rule_codes", []) if isinstance(decision, dict) else [],
        "reasons": reasons,
        "total": decision.get("total") if isinstance(decision, dict) else None,
        "clarification_requirements": clarification_requirements,
        "approval_requirement": approval_requirement,
        "outgoing_message": outgoing_message,
        "guard_result": guard_result,
        "transaction_status": transaction_status,
        "audit_trace": audit_trace,
        "agent_trace": agent_trace or [],
        "fixture_marker": "SYNTHETIC_TEST_DATA" if any(
            r.get("fixture_marker") == "SYNTHETIC_TEST_DATA" for r in source_references) else None,
    }
    return payload


def canonical_digest(order: dict) -> str:
    return order_hash(order)
