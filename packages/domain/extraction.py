"""Deterministic field extraction from text evidence."""
from __future__ import annotations

import re

from .catalogue import Catalogue, normalize
from .envelopes import FieldEnvelope

AMOUNT_RE = re.compile(r"(?:Rs\.?|₹|INR)\s?(\d+(?:\.\d{1,2})?)|\b(\d+(?:\.\d{1,2})?)\b")
DATE_RE = re.compile(r"\b(\d{1,2}[-/]\d{1,2}[-/]\d{2,4})\b")
QTY_RE = re.compile(r"\b(\d+)\s*(cartons?|boxes?|bags?|packs?|kg|litre|pcs?|कार्टन|डिब्बा|पैकेट)\b", re.IGNORECASE)


def _span(text: str, start: int, end: int) -> dict:
    return {"start": start, "end": end, "text": text[start:end]}


def extract_from_text(text: str, source_ref: str, catalogue: Catalogue = None) -> dict:
    catalogue = catalogue or Catalogue()
    amounts, dates, items = [], [], []
    for match in AMOUNT_RE.finditer(text or ""):
        value = match.group(1) or match.group(2)
        amounts.append(FieldEnvelope(value=value, type="money", source_ref=source_ref,
                                     source_span=_span(text, match.start(), match.end()),
                                     extraction_method="DETERMINISTIC",
                                     verification_status="DETERMINISTIC_VERIFIED").to_dict())
    for match in DATE_RE.finditer(text or ""):
        dates.append(FieldEnvelope(value=match.group(1), type="date", source_ref=source_ref,
                                   source_span=_span(text, match.start(), match.end()),
                                   extraction_method="DETERMINISTIC",
                                   verification_status="DETERMINISTIC_VERIFIED").to_dict())

    normalized = normalize(text or "")
    used = []
    for row in sorted(catalogue.rows, key=lambda r: max(len(a) for a in r.aliases), reverse=True):
        for alias in sorted(row.aliases, key=len, reverse=True):
            na = normalize(alias)
            if not na:
                continue
            m_alias = re.search(rf"(?<!\w){re.escape(na)}(?!\w)", normalized)
            if not m_alias:
                continue
            pos = m_alias.start()
            if any(abs(pos - u) < len(na) for u in used):
                continue
            used.append(pos)
            window = normalized[max(0, pos - 40): pos + len(na) + 40]
            qmatch = QTY_RE.search(window)
            quantity = int(qmatch.group(1)) if qmatch else 1
            items.append({
                "description": alias,
                "requested_quantity": quantity,
                "unit": row.unit,
                "price": {"amount_minor": row.price_minor, "currency": "INR", "exponent": 2,
                          "display": f"INR {row.price_minor // 100}.{row.price_minor % 100:02d}"},
                "sku_hint": row.sku,
                "field": FieldEnvelope(value=alias, type="item_code", source_ref=source_ref,
                                       source_span={"start": pos, "end": pos + len(na)},
                                       extraction_method="DETERMINISTIC",
                                       verification_status="DETERMINISTIC_VERIFIED").to_dict(),
            })
            break
        if len(items) >= 5:
            break
    return {"amounts": amounts, "dates": dates, "items": items, "text": text}
