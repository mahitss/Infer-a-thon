"""Authoritative order lifecycle shared by API, agent, UI and storage."""
from __future__ import annotations

STATES = (
    "RECEIVED", "EVIDENCE_STORED", "FORMAT_IDENTIFIED", "CONTENT_EXTRACTED",
    "FIELDS_VALIDATED", "CUSTOMER_RESOLVED", "PRODUCTS_MATCHED", "RULES_EVALUATED",
    "DECISION_MADE", "CLARIFICATION_REQUIRED", "HOLD", "REJECTED",
    "HUMAN_APPROVAL_REQUIRED", "APPROVED", "GUARDED", "EXECUTED_MOCK",
    "COMPLETED", "FAILED",
)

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
    "APPROVED": {"GUARDED", "HOLD"},
    "GUARDED": {"EXECUTED_MOCK", "HOLD"},
    "EXECUTED_MOCK": {"COMPLETED"},
    "COMPLETED": set(), "FAILED": set(), "REJECTED": set(),
}


class LifecycleError(ValueError):
    pass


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
