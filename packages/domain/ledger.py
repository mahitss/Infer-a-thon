"""Synthetic inventory and credit ledger snapshots. Read-only facts."""
from __future__ import annotations

from dataclasses import dataclass

MARKER = "SYNTHETIC_TEST_DATA"

# sku: (on_hand, reserved)
SYNTHETIC_INVENTORY = {
    "SN-ACK-012": (24, 0), "SN-SGR-001": (100, 10), "SN-ATA-005": (40, 12),
    "SN-RIC-010": (20, 5), "SN-DAL-001": (80, 20), "SN-OIL-001": (60, 10),
    "SN-SAL-001": (200, 50), "SN-TEA-002": (30, 5), "SN-BIS-003": (50, 10),
    "SN-NOT-100": (500, 100), "SN-PEN-050": (1000, 200), "SN-OLD-009": (5, 5),
}

# customer_id: (credit_limit_minor, outstanding_minor, status, price_list_id)
SYNTHETIC_CREDIT = {
    "C-001": (500000, 120000, "ACTIVE", "PL-A"),
    "C-002": (200000, 195000, "ACTIVE", "PL-B"),
    "C-003": (800000, 100000, "ACTIVE", "PL-A"),
    "C-004": (300000, 50000, "ACTIVE", "PL-B"),
    "C-005": (100000, 90000, "INACTIVE", "PL-A"),
}


@dataclass(frozen=True)
class InventoryFact:
    sku: str
    on_hand: int
    reserved: int
    snapshot_id: str
    fixture_marker: str = MARKER

    @property
    def available(self) -> int:
        return self.on_hand - self.reserved

    def to_dict(self) -> dict:
        return {"sku": self.sku, "on_hand": self.on_hand, "reserved": self.reserved,
                "available": self.available, "snapshot_id": self.snapshot_id,
                "fixture_marker": self.fixture_marker}


@dataclass(frozen=True)
class CreditFact:
    customer_id: str
    limit_minor: int
    outstanding_minor: int
    status: str
    price_list_id: str
    snapshot_id: str
    fixture_marker: str = MARKER

    def to_dict(self) -> dict:
        return {"customer_id": self.customer_id, "credit_limit_minor": self.limit_minor,
                "outstanding_minor": self.outstanding_minor, "status": self.status,
                "price_list_id": self.price_list_id, "snapshot_id": self.snapshot_id,
                "fixture_marker": self.fixture_marker}


class Ledger:
    def __init__(self, inventory=SYNTHETIC_INVENTORY, credit=SYNTHETIC_CREDIT,
                 snapshot_id="snap-001"):
        self.inventory = inventory
        self.credit = credit
        self.snapshot_id = snapshot_id

    def inventory_for(self, sku: str) -> InventoryFact:
        on_hand, reserved = self.inventory.get(sku, (0, 0))
        return InventoryFact(sku, on_hand, reserved, self.snapshot_id)

    def credit_for(self, customer_id: str) -> CreditFact:
        limit, outstanding, status, price_list = self.credit.get(
            customer_id, (0, 0, "UNKNOWN", "PL-A"))
        return CreditFact(customer_id, limit, outstanding, status, price_list, self.snapshot_id)
