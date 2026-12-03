"""Deterministic business rules. The LLM never writes these outcomes."""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional

from .catalogue import Catalogue
from .lifecycle import readonly_transition_map
from .money import Money

OUTCOMES = {"ACCEPT", "PARTIAL_FULFILMENT", "HOLD", "CLARIFICATION_REQUIRED",
            "REJECT", "HUMAN_APPROVAL_REQUIRED"}

# Derived strictly read-only from the sole authoritative lifecycle module (F-17).
ALLOWED_TRANSITIONS = readonly_transition_map()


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

    def __init__(self, catalogue: Optional[Catalogue] = None):
        self.catalogue = catalogue or Catalogue()

    def evaluate(self, *, items: list, customer: dict, inventory: list, credit: dict,
                 history: list, allow_partial: bool = False,
                 price_mismatch: bool = False) -> DecisionOutcome:
        codes: list = []
        reasons: list = []
        snapshot_id = credit.get("snapshot_id", "snap-001")

        if credit.get("status") != "ACTIVE":
            return DecisionOutcome("HOLD", ["SYN-CUS-01"],
                                   ["Customer is not active in synthetic ledger"], snapshot_id=snapshot_id)
        if not items or any(item.get("match_result") != "MATCH_CONFIRMED" for item in items):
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

        def effective_qty(item: dict) -> int:
            raw = item.get("effective_quantity")
            return raw if isinstance(raw, int) and raw > 0 else item["requested_quantity"]

        order_key = tuple(sorted((i["sku"], effective_qty(i)) for i in items))
        requested_key = tuple(sorted((i["sku"], i["requested_quantity"]) for i in items))
        for prior in history or []:
            prior_key = tuple(sorted((i.get("sku"), i.get("quantity")) for i in prior.get("items", [])))
            if prior.get("outcome") == "EXECUTED_MOCK" and prior_key in (order_key, requested_key):
                return DecisionOutcome("HOLD", ["SYN-DUP-01"],
                                       ["Duplicate of an already executed synthetic order"],
                                       snapshot_id=snapshot_id)

        def available_of(fact):
            return fact.available if hasattr(fact, "available") else int(fact.get("available", 0))

        def is_active_sku(item: dict) -> bool:
            status = item.get("catalogue_status")
            if status is None:
                row = self.catalogue.by_sku(item.get("sku", ""))
                status = row.status if row else "ACTIVE"
            return str(status).upper() == "ACTIVE"

        total = Money.zero()
        fulfillable_total = Money.zero()
        shortfalls = []
        discontinued_skus = []
        fulfillable_active_count = 0
        for item, inv in zip(items, inventory):
            qty = effective_qty(item)
            try:
                line_total = Money.from_dict(item["price"]).multiply(qty)
                total = total.add(line_total)
            except ValueError as exc:
                return DecisionOutcome("CLARIFICATION_REQUIRED", ["SYN-CUR-01"],
                                       ["Currency requires clarification: " + str(exc)],
                                       snapshot_id=snapshot_id)
            avail = available_of(inv)
            if not is_active_sku(item):
                discontinued_skus.append(item["sku"])
                shortfalls.append({"sku": item["sku"], "available": 0, "required": qty,
                                   "reason": "DISCONTINUED"})
            elif avail < qty:
                shortfalls.append({"sku": item["sku"], "available": avail, "required": qty})
            else:
                fulfillable_active_count += 1
                try:
                    fulfillable_total = fulfillable_total.add(line_total)
                except ValueError as exc:
                    return DecisionOutcome("CLARIFICATION_REQUIRED", ["SYN-CUR-01"],
                                           ["Currency requires clarification: " + str(exc)],
                                           snapshot_id=snapshot_id)
        if shortfalls:
            if allow_partial and fulfillable_active_count > 0:
                codes.append("SYN-STK-03")
                reasons.append("Partial fulfilment available for at least one active item")
                return DecisionOutcome("PARTIAL_FULFILMENT", codes, reasons, fulfillable_total,
                                       shortfalls, True, snapshot_id)
            if discontinued_skus:
                codes.append("SYN-CAT-01")
                reasons.append("Discontinued SKU cannot be fulfilled: " + ", ".join(discontinued_skus))
            if any("reason" not in s for s in shortfalls):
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
