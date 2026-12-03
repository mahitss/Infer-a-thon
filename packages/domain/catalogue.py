"""Fictional distributor catalogue. Every row is SYNTHETIC_TEST_DATA."""
from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass, field
from typing import Optional

MARKER = "SYNTHETIC_TEST_DATA"

# SKU, name, brand, category, pack, unit, units_per_carton, price_minor, status, aliases
ROWS = [
    ("SN-ACK-012", "Beverage base 12 pack", "Synack", "Beverages", "12 x 100 ml", "pack", 12, 14400, "ACTIVE",
     ["maggi 12 wala box", "12 wali maggi", "मैगी 12 वाला डिब्बा", "maggi box"]),
    ("SN-SGR-001", "Refined sugar", "Synack", "Staples", "1 kg", "kg", 10, 4200, "ACTIVE",
     ["sugar", "चीनी", "cheeni", "2 carton sugar"]),
    ("SN-ATA-005", "Whole wheat atta", "Bharat Mills", "Staples", "5 kg", "bag", 1, 21500, "ACTIVE",
     ["atta 5kg", "आटा 5 किलो", "atta 5k", "whole wheat atta"]),
    ("SN-RIC-010", "Basmati rice", "Bharat Mills", "Staples", "10 kg", "bag", 1, 68000, "ACTIVE",
     ["rice 10kg", "चावल", "chawal 10k", "basmati"]),
    ("SN-DAL-001", "Toor dal", "Bharat Mills", "Pulses", "1 kg", "kg", 10, 13500, "ACTIVE",
     ["dal", "दाल", "toor dal", "arhar dal"]),
    ("SN-OIL-001", "Sunflower oil", "Synack", "Edibles", "1 L", "litre", 12, 14200, "ACTIVE",
     ["oil", "तेल", "tel 1L", "sunflower oil"]),
    ("SN-SAL-001", "Iodised salt", "Synack", "Staples", "1 kg", "kg", 20, 2800, "ACTIVE",
     ["salt", "नमक", "namak"]),
    ("SN-TEA-002", "Tea leaves", "Hillbrand", "Beverages", "500 g", "pack", 20, 24000, "ACTIVE",
     ["tea", "चाय", "chai 500", "tea leaves"]),
    ("SN-BIS-003", "Breakfast biscuits", "Hillbrand", "Snacks", "12 x 50 g", "box", 6, 9600, "ACTIVE",
     ["biscuit box", "बिस्किट", "biskit 12", " biscuits"]),
    ("SN-NOT-100", "Notebook A4", "PaperCo", "Stationery", "100 pages", "piece", 20, 5500, "ACTIVE",
     ["notebook", "नोटबुक", "copy 100"]),
    ("SN-PEN-050", "Ball pen", "PaperCo", "Stationery", "10 pcs", "packet", 50, 3000, "ACTIVE",
     ["pen packet", "पेन", "pen 10"]),
    ("SN-OLD-009", "Legacy detergent", "Synack", "Home", "2 kg", "pack", 5, 19000, "DISCONTINUED",
     ["old detergent", "legacy detergent", "पुराना डिटर्जेंट"]),
]


@dataclass(frozen=True)
class Sku:
    sku: str
    name: str
    brand: str
    category: str
    pack_size: str
    unit: str
    units_per_carton: int
    price_minor: int
    status: str
    aliases: tuple = field(default_factory=tuple)

    def to_dict(self) -> dict:
        return {"sku": self.sku, "name": self.name, "brand": self.brand,
                "category": self.category, "pack_size": self.pack_size, "unit": self.unit,
                "units_per_carton": self.units_per_carton, "price_minor": self.price_minor,
                "price_display": f"INR {self.price_minor // 100}.{self.price_minor % 100:02d}",
                "status": self.status, "aliases": list(self.aliases),
                "fixture_marker": MARKER}


SKU_CATALOGUE = tuple(Sku(*row) for row in ROWS)


def normalize(text: str) -> str:
    text = unicodedata.normalize("NFKC", str(text or "")).lower()
    text = re.sub(r"[^\w\s]+", " ", text)
    return re.sub(r"\s+", " ", text).strip()


def tokens(text: str) -> set:
    return set(normalize(text).split())


class Catalogue:
    def __init__(self, rows=SKU_CATALOGUE):
        self.rows = tuple(rows)

    def by_sku(self, sku: str) -> Optional[Sku]:
        return next((r for r in self.rows if r.sku == sku), None)

    def search(self, description: str) -> list:
        query = normalize(description)
        if not query:
            return []
        qtokens = tokens(query)
        results = []
        for row in self.rows:
            best = 0.0
            matched_alias = None
            for alias in row.aliases:
                score = 0.0
                na = normalize(alias)
                if na == query:
                    score, matched_alias = 1.0, alias
                elif na in query or query in na:
                    score = 0.85
                    if score > best:
                        matched_alias = alias
                else:
                    atokens = tokens(alias)
                    overlap = len(qtokens & atokens)
                    if overlap:
                        jaccard = overlap / len(qtokens | atokens)
                        containment = overlap / max(1, len(atokens))
                        score = 0.6 * jaccard + 0.4 * containment
                        if score > best:
                            matched_alias = alias
                best = max(best, score)
            if best > 0:
                results.append({"sku": row.sku, "score": round(best, 4),
                                "alias": matched_alias, "row": row})
        results.sort(key=lambda r: (-r["score"], r["sku"]))
        return results
