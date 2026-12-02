"""Genuine deterministic text extraction for multilingual B2B orders."""
from __future__ import annotations

import re

from packages.domain.catalogue import Catalogue, normalize

from .models import ExtractionBundle, ExtractedField

AMOUNT_RE = re.compile(r"(?:₹|Rs\.?|INR|रुपये\s*)\s?(\d+(?:\.\d{1,2})?)|(\d+(?:\.\d{1,2})?)\s*(?:₹|Rs\.?|INR|रुपये)")
DATE_RE = re.compile(r"\b(\d{1,2}[/-]\d{1,2}[/-]\d{2,4})\b|\b(kal|tomorrow|कल)\b", re.IGNORECASE)
QTY_RE = re.compile(r"(\d+)\s*(cartons?|boxes?|bags?|packs?|pcs?|kg|litre|लिटर|कार्टन|डिब्बा|पैकेट|किलो)", re.IGNORECASE)
HINGLISH = {"bhej", "bhej dena", "bhej do", "dena", "do", "aur", "kal", "bhai", "wala", "tak"}
DEVANAGARI = re.compile("[\u0900-\u097f]")


def detect_language(text: str) -> str:
    if DEVANAGARI.search(text or ""):
        return "hi"
    lowered = normalize(text or "")
    if any(word in lowered for word in HINGLISH):
        return "hinglish"
    return "en"


def field(name, value, ftype, text, start, end, state="EXPLICITLY_EXTRACTED",
          method="DETERMINISTIC", confidence=None, raw=None):
    return ExtractedField(name=name, value=value, field_type=ftype, state=state,
                          source_ref="", span={"start": start, "end": end,
                                               "text": text[start:end]},
                          extraction_method=method, confidence=confidence,
                          raw=raw if raw is not None else text[start:end]).to_dict()


def extract_text_order_fields(text: str, source_ref: str,
                              catalogue: Catalogue = None) -> ExtractionBundle:
    """Extract real fields from text with exact source spans. No mutation of source text."""
    catalogue = catalogue or Catalogue()
    text = text or ""
    language = detect_language(text)
    fields: list = []
    items: list = []

    for m in AMOUNT_RE.finditer(text):
        value = m.group(1) or m.group(2)
        fields.append(field("amount", value, "money", text, m.start(), m.end()))
    for m in DATE_RE.finditer(text):
        fields.append(field("delivery_request", m.group(0), "date", text, m.start(), m.end()))
    for m in QTY_RE.finditer(text):
        fields.append(field("quantity", int(m.group(1)), "integer", text, m.start(), m.end(),
                            raw=m.group(0)))
        fields.append(field("unit", m.group(2), "string", text, m.start(), m.end()))

    normalized = normalize(text)
    used = []
    for row in sorted(catalogue.rows, key=lambda r: max(len(a) for a in r.aliases), reverse=True):
        for alias in sorted(row.aliases, key=len, reverse=True):
            na = normalize(alias)
            pos = normalized.find(na)
            if pos < 0 or any(abs(pos - u) < len(na) for u in used):
                continue
            used.append(pos)
            window = text[max(0, pos - 40): pos + len(na) + 40]
            qmatches = list(QTY_RE.finditer(window))
            pack_units = {"kg", "kilo", "litre", "लिटर", "किलो"}
            explicit = [m for m in qmatches if m.group(2).lower() not in pack_units]
            qm = explicit[-1] if explicit else (qmatches[-1] if qmatches else None)
            negative = re.search(r"-\s*" + (qm.group(1) if qm else r"\d+") +
                                 r"\s*" + (qm.group(2) if qm else r"\w+"),
                                 window, re.IGNORECASE) if qm else None
            qty = None if negative else (int(qm.group(1)) if qm else None)
            items.append({"sku_candidate": row.sku, "description": alias,
                          "product_description": alias,
                          "requested_quantity": qty,
                          "unit": (qm.group(2) if qm else row.unit),
                          "price": {"amount_minor": row.price_minor, "currency": "INR",
                                    "exponent": 2,
                                    "display": "INR " + str(row.price_minor // 100) + "." +
                                               format(row.price_minor % 100, "02d")},
                          "pack_size": row.pack_size,
                          "source_span": {"start": pos, "end": pos + len(na)},
                          "state": "EXPLICITLY_EXTRACTED",
                          "extraction_method": "DETERMINISTIC_CATALOGUE_ALIAS",
                          "customer_reference": None,
                          "fixture_marker": "SYNTHETIC_TEST_DATA"})
            break
        if len(items) >= 5:
            break

    notes = []
    if not items:
        notes.append("NO_PRODUCT_REFERENCE_EXTRACTED")
        status = "PARTIALLY_EXTRACTED"
    else:
        status = "EXTRACTED"
    if any(i["requested_quantity"] is None for i in items):
        notes.append("QUANTITY_UNRESOLVED")
        status = "PARTIALLY_EXTRACTED"
    return ExtractionBundle(source_ref=source_ref, original_text=text, language=language,
                            fields=fields, items=items, processing_status=status,
                            extraction_method="DETERMINISTIC_TEXT",
                            notes=notes)
