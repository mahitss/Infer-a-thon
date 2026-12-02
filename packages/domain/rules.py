"""Deterministic business rules. The LLM never writes these outcomes."""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional

from .money import Money

OUTCOMES = {"ACCEPT", "PARTIAL_FULFILMENT", "HOLD", "CLARIFICATION_REQUIRED",
            "REJECT", "HUMAN_APPROVAL_REQUIRED"}

ALLOWED_TRANSITIONS = {
    "CLARIFICATION_REQUIRED": {"NEW", "HOLD", "HUMAN_APPROVAL_REQUIRED"},
    "HOLD": {"NEW", "CLARIFICATION_REQUIRED"},
    "PARTIAL_FULFILMENT": {"HUMAN_APPROVAL_REQUIRED"},
    "HUMAN_APPROVAL_REQUIRED": {"ACCEPT", "PARTIAL_FULFILMENT", "EXECUTED_MOCK", "REJECT"},
    "ACCEPT": {"EXECUTED_MOCK"},
    "REJECT": set(),
}


@dataclass
class DecisionOutcome:
    outcome: str
    rule_codes: list = field(default_factory=list)
    reasons: list = field(default_factory=list)
    total: Optional[Money] = None
    shortfalls: list = field(default_factory=list)
    requires_approval: bool = False
    snapshot_id: str = ""

    def to_dict(self) -> dict:
        return {"decision": self.outcome, "rule_codes": list(self.rule_codes),
                "reasons": list(self.reasons),
                "total": self.total.to_dict() if self.total else None,
                "shortfalls": list(self.shortfalls),
                "approval_required": self.requires_approval,
                "snapshot_id": self.snapshot_id,
                "fixture_marker": "SYNTHETIC_TEST_DATA"}


class DecisionEngine:
    """Synthetic distributor policy. Version 1.0."""

    VERSION = "1.0"

    def evaluate(self, *, items: list, customer: dict, inventory: list, credit: dict,
                 history: list, allow_partial: bool = False,
                 price_mismatch: bool = False) -> DecisionOutcome:
        codes: list = []
        reasons: list = []
        snapshot_id = credit.get("snapshot_id", "snap-001")

        if credit.get("status") != "ACTIVE":
            return DecisionOutcome("HOLD", ["SYN-CUS-01"],
                                   ["Customer is not active in synthetic ledger"], snapshot_id=snapshot_id)
        if any(item.get("match_result") != "MATCH_CONFIRMED" for item in items):
            return DecisionOutcome("CLARIFICATION_REQUIRED", ["SYN-AMB-01"],
                                   ["At least one item is not matched to a confirmed SKU"],
                                   snapshot_id=snapshot_id)
        if any(type(item.get("requested_quantity")) is not int or item["requested_quantity"] <= 0
               for item in items):
            return DecisionOutcome("CLARIFICATION_REQUIRED", ["SYN-QTY-01"],
                                   ["Invalid quantity"], snapshot_id=snapshot_id)
        if price_mismatch:
            return DecisionOutcome("CLARIFICATION_REQUIRED", ["SYN-PRC-01"],
                                   ["Quoted price does not match synthetic price list"],
                                   snapshot_id=snapshot_id)

        order_key = tuple(sorted((i["sku"], i["requested_quantity"]) for i in items))
        for prior in history or []:
            prior_key = tuple(sorted((i.get("sku"), i.get("quantity")) for i in prior.get("items", [])))
            if prior.get("outcome") == "EXECUTED_MOCK" and prior_key == order_key:
                return DecisionOutcome("HOLD", ["SYN-DUP-01"],
                                       ["Duplicate of an already executed synthetic order"],
                                       snapshot_id=snapshot_id)

        def available_of(fact):
            return fact.available if hasattr(fact, "available") else int(fact.get("available", 0))

        total = Money.zero()
        shortfalls = []
        for item, inv in zip(items, inventory):
            qty = item["requested_quantity"]
            line_total = Money.from_dict(item["price"]).multiply(qty)
            total = total.add(line_total)
            if available_of(inv) < qty:
                shortfalls.append({"sku": item["sku"], "available": available_of(inv), "required": qty})
        if shortfalls:
            if allow_partial and any(available_of(inv) > 0 for inv in inventory):
                codes.append("SYN-STK-03")
                reasons.append("Partial fulfilment available for at least one item")
                return DecisionOutcome("PARTIAL_FULFILMENT", codes, reasons, total, shortfalls,
                                       True, snapshot_id)
            codes.append("SYN-STK-02")
            reasons.append("Insufficient synthetic stock")
            return DecisionOutcome("HOLD", codes, reasons, total, shortfalls, False, snapshot_id)

        limit = Money(int(credit["credit_limit_minor"]))
        outstanding = Money(int(credit["outstanding_minor"]))
        if outstanding.add(total) > limit:
            return DecisionOutcome("HOLD", ["SYN-CR-02"],
                                   ["Order plus outstanding balance exceeds synthetic credit limit"],
                                   total, [], False, snapshot_id)

        codes.extend(["SYN-STK-01", "SYN-CR-01", "SYN-APR-01"])
        reasons.extend(["All items available", "Credit check passed",
                        "Financial commitment requires human approval"])
        return DecisionOutcome("HUMAN_APPROVAL_REQUIRED", codes, reasons, total, [], True, snapshot_id)
