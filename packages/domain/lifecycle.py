"""Authoritative order lifecycle shared by API, agent, UI and storage."""
from __future__ import annotations

from types import MappingProxyType

STATES = (
    "RECEIVED", "EVIDENCE_STORED", "FORMAT_IDENTIFIED", "CONTENT_EXTRACTED",
    "FIELDS_VALIDATED", "CUSTOMER_RESOLVED", "PRODUCTS_MATCHED", "RULES_EVALUATED",
    "DECISION_MADE", "CLARIFICATION_REQUIRED", "HOLD", "REJECTED",
    "HUMAN_APPROVAL_REQUIRED", "APPROVED", "GUARDED", "EXECUTED_MOCK",
    "COMPLETED", "FAILED",
)

TERMINAL_STATES = frozenset({"COMPLETED", "FAILED", "REJECTED"})

TRANSITIONS = {
    "RECEIVED": {"EVIDENCE_STORED"},
    "EVIDENCE_STORED": {"FORMAT_IDENTIFIED"},
    "FORMAT_IDENTIFIED": {"CONTENT_EXTRACTED", "FAILED"},
    "CONTENT_EXTRACTED": {"FIELDS_VALIDATED", "FAILED"},
    "FIELDS_VALIDATED": {"CUSTOMER_RESOLVED", "CLARIFICATION_REQUIRED"},
    "CUSTOMER_RESOLVED": {"PRODUCTS_MATCHED", "CLARIFICATION_REQUIRED"},
    "PRODUCTS_MATCHED": {"RULES_EVALUATED", "CLARIFICATION_REQUIRED"},
    "RULES_EVALUATED": {"DECISION_MADE"},
    "DECISION_MADE": {"CLARIFICATION_REQUIRED", "HOLD", "REJECTED",
                      "HUMAN_APPROVAL_REQUIRED"},
    "CLARIFICATION_REQUIRED": {"FIELDS_VALIDATED", "HOLD", "REJECTED"},
    "HOLD": {"FIELDS_VALIDATED", "REJECTED"},
    "HUMAN_APPROVAL_REQUIRED": {"APPROVED", "HOLD", "REJECTED"},
    "APPROVED": {"GUARDED", "HOLD", "REJECTED"},
    "GUARDED": {"EXECUTED_MOCK", "HOLD"},
    "EXECUTED_MOCK": {"COMPLETED"},
    "COMPLETED": set(), "FAILED": set(), "REJECTED": set(),
}


class LifecycleError(ValueError):
    pass


def is_terminal(state: str) -> bool:
    return state in TERMINAL_STATES


def readonly_transition_map() -> MappingProxyType:
    """Return a read-only mapping derived directly from TRANSITIONS."""
    return MappingProxyType({k: frozenset(v) for k, v in TRANSITIONS.items()})


def outcome_to_lifecycle_state(decision_value: str) -> str:
    """Map deterministic business decision outcome to authoritative post-DECISION_MADE state."""
    return {
        "CLARIFICATION_REQUIRED": "CLARIFICATION_REQUIRED",
        "HOLD": "HOLD",
        "REJECT": "REJECTED",
        "REJECTED": "REJECTED",
        "HUMAN_APPROVAL_REQUIRED": "HUMAN_APPROVAL_REQUIRED",
        "PARTIAL_FULFILMENT": "HUMAN_APPROVAL_REQUIRED",
        "ACCEPT": "HUMAN_APPROVAL_REQUIRED",
    }.get(decision_value, "FAILED")


def validate_transition(current: str, next_state: str) -> None:
    if current not in STATES or next_state not in STATES:
        raise LifecycleError("unknown lifecycle state")
    if next_state not in TRANSITIONS.get(current, set()):
        raise LifecycleError("invalid transition: " + current + " -> " + next_state)


def advance(history: list, state: str) -> list:
    if history:
        validate_transition(history[-1], state)
    else:
        if state != "RECEIVED":
            raise LifecycleError("lifecycle must begin with RECEIVED")
    return list(history) + [state]


def transition_order(order: dict, next_state: str) -> dict:
    """Validate and advance an order's embedded lifecycle object atomically."""
    lc = dict(order.get("lifecycle") or {})
    history = list(lc.get("history") or [])
    current = lc.get("state") or (history[-1] if history else None)
    if not current or not history:
        raise LifecycleError("order missing valid lifecycle state")
    validate_transition(current, next_state)
    new_history = advance(history, next_state)
    updated = dict(order)
    updated["lifecycle"] = {"state": next_state, "history": new_history}
    return updated
