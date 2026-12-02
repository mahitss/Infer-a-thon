"""Customer identity resolution, separate from product matching."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Optional

MARKER = "SYNTHETIC_TEST_DATA"


@dataclass(frozen=True)
class Customer:
    customer_id: str
    display_name: str
    aliases: tuple
    status: str = "ACTIVE"

    def to_dict(self) -> dict:
        return {"customer_id": self.customer_id, "display_name": self.display_name,
                "aliases": list(self.aliases), "status": self.status,
                "fixture_marker": MARKER}


SYNTHETIC_CUSTOMERS = (
    Customer("C-001", "Sharma Distributors", ("sharma", "sharma distributors", "c-001")),
    Customer("C-002", "Verma Traders", ("verma", "verma traders", "c-002")),
    Customer("C-003", "Gupta Wholesale", ("gupta", "gupta wholesale", "c-003")),
    Customer("C-004", "Mehta Stores", ("mehta", "mehta stores", "c-004")),
    Customer("C-005", "Inactive Traders", ("inactive", "inactive traders", "c-005"), "INACTIVE"),
)


class IdentityResolver:
    def __init__(self, customers=SYNTHETIC_CUSTOMERS):
        self.customers = customers

    def resolve(self, sender_ref: str) -> dict:
        if not sender_ref or not isinstance(sender_ref, str):
            return {"status": "UNKNOWN_CUSTOMER", "customer_id": None, "candidates": []}
        key = sender_ref.strip().lower()
        matches = [c for c in self.customers if key == c.customer_id.lower()
                   or key in tuple(a.lower() for a in c.aliases)]
        if len(matches) == 1:
            return {"status": "RESOLVED", "customer_id": matches[0].customer_id,
                    "candidates": [matches[0].customer_id]}
        if len(matches) > 1:
            return {"status": "AMBIGUOUS_SENDER", "customer_id": None,
                    "candidates": [c.customer_id for c in matches]}
        return {"status": "UNKNOWN_CUSTOMER", "customer_id": None, "candidates": []}
