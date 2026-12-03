"""Genuine deterministic text extraction for multilingual B2B orders."""
from __future__ import annotations

import re

from packages.domain.catalogue import Catalogue, normalize

from .models import ExtractionBundle, ExtractedField

AMOUNT_RE = re.compile(
    r"(?:₹|Rs\.?|INR|रुपये\s*)\s?(\d+(?:\.\d{1,2})?)|"
    r"(\d+(?:\.\d{1,2})?)\s*(?:₹|Rs\.?|INR|रुपये)|"
    r"(?:\bat\s+|@\s*)(\d+(?:\.\d{1,2})?)",
    re.IGNORECASE,
)
DATE_RE = re.compile(r"\b(\d{1,2}[/-]\d{1,2}[/-]\d{2,4})\b|\b(kal|tomorrow|कल)\b", re.IGNORECASE)
QTY_RE = re.compile(
    r"(-?\d+)\s*(cartons?|boxes?|bags?|packs?|packets?|pieces?|pcs?|kilograms?|kgs?|kg|kilo|litres?|liters?|litre)\b",
    re.IGNORECASE,
)
DEVANAGARI_QTY_RE = re.compile(
    r"(-?\d+)\s*(लिटर|कार्टन|डिब्बा|पैकेट|किलो)",
    re.IGNORECASE,
)
HINGLISH_WORDS = re.compile(
    r"\b(?:bhej(?:\s+dena|\s+do)?|dena|aur|kal|bhai|wala|wali|tak|chahiye|nahi|mat|karo|ki|ke)\b",
    re.IGNORECASE,
)
NEGATION_RE = re.compile(
    r"\b(?:do\s+not|don'?t|does\s+not|doesn'?t|did\s+not|not\s+want|no\s+need|never|cancel(?:led)?|stop|mat|nahi|no\s+make\s+it)\b|नहीं|मत",
    re.IGNORECASE,
)
DEVANAGARI = re.compile("[\u0900-\u097f]")

UNIT_ALIASES = {
    "carton": "carton", "cartons": "carton", "कार्टन": "carton",
    "box": "box", "boxes": "box", "डिब्बा": "box",
    "bag": "bag", "bags": "bag",
    "pack": "pack", "packs": "pack", "पैकेट": "pack",
    "packet": "packet", "packets": "packet",
    "piece": "piece", "pieces": "piece", "pcs": "piece", "pc": "piece",
    "kg": "kg", "kgs": "kg", "kilo": "kg", "kilogram": "kg", "kilograms": "kg", "किलो": "kg",
    "litre": "litre", "litres": "litre", "liter": "litre", "liters": "litre", "लिटर": "litre",
}


def normalize_unit(unit: str | None) -> str:
    low = str(unit or "").strip().lower()
    return UNIT_ALIASES.get(low, low)


def detect_language(text: str) -> str:
    if DEVANAGARI.search(text or ""):
        return "hi"
    if HINGLISH_WORDS.search(text or ""):
        return "hinglish"
    return "en"


def field(name, value, ftype, text, start, end, state="EXPLICITLY_EXTRACTED",
          method="DETERMINISTIC", confidence=None, raw=None):
    return ExtractedField(name=name, value=value, field_type=ftype, state=state,
                          source_ref="", span={"start": start, "end": end,
                                               "text": text[start:end]},
                          extraction_method=method, confidence=confidence,
                          raw=raw if raw is not None else text[start:end]).to_dict()


def _iter_qty_matches(segment: str) -> list:
    matches = list(QTY_RE.finditer(segment))
    seen_spans = {(m.start(), m.end()) for m in matches}
    for m in DEVANAGARI_QTY_RE.finditer(segment):
        if (m.start(), m.end()) not in seen_spans:
            matches.append(m)
    matches.sort(key=lambda m: m.start())
    return matches


def extract_text_order_fields(text: str, source_ref: str,
                              catalogue: Catalogue = None) -> ExtractionBundle:
    """Extract real fields from text with exact source spans. No mutation of source text."""
    catalogue = catalogue or Catalogue()
    text = text or ""
    language = detect_language(text)
    fields: list = []
    items: list = []

    for m in AMOUNT_RE.finditer(text):
        value = m.group(1) or m.group(2) or m.group(3)
        fields.append(field("amount", value, "money", text, m.start(), m.end()))
    for m in DATE_RE.finditer(text):
        fields.append(field("delivery_request", m.group(0), "date", text, m.start(), m.end()))
    for m in _iter_qty_matches(text):
        val = int(m.group(1))
        fields.append(field("quantity", abs(val) if val < 0 else val, "integer", text, m.start(), m.end(),
                            raw=m.group(0)))
        fields.append(field("unit", m.group(2), "string", text, m.start(), m.end()))

    notes: list = []
    normalized = normalize(text)
    has_doc_negation = bool(NEGATION_RE.search(text) or NEGATION_RE.search(normalized))
    if has_doc_negation:
        notes.append("NEGATION_OR_CANCELLATION")

    raw_clauses = []
    start = 0
    for sep in re.finditer(r"[;\n]+|\band\b|\bbut\b|\bor\b|\baur\b", text, re.IGNORECASE):
        if sep.start() > start:
            raw_clauses.append((start, text[start:sep.start()]))
        start = sep.end()
    if start < len(text):
        raw_clauses.append((start, text[start:]))
    if not raw_clauses:
        raw_clauses = [(0, text)]

    norm_clauses = []
    full_norm_parts = []
    offset = 0
    for raw_start, raw_chunk in raw_clauses:
        nc = normalize(raw_chunk)
        if not nc:
            continue
        c_start = offset
        c_end = offset + len(nc)
        norm_clauses.append((c_start, c_end, nc, raw_chunk))
        full_norm_parts.append(nc)
        offset = c_end + 1
    normalized = " ".join(full_norm_parts)
    if not norm_clauses:
        norm_clauses = [(0, len(normalized), normalized, text)]

    used = []
    for row in sorted(catalogue.rows, key=lambda r: max(len(a) for a in r.aliases), reverse=True):
        matched_row = False
        for alias in sorted(row.aliases, key=len, reverse=True):
            na = normalize(alias)
            if not na:
                continue
            for c_start, c_end, nc, raw_chunk in norm_clauses:
                m_alias = re.search(rf"(?<!\w){re.escape(na)}(?!\w)", nc)
                if not m_alias:
                    continue
                pos = c_start + m_alias.start()
                if any(abs(pos - u) < len(na) for u in used):
                    continue
                used.append(pos)
                matched_row = True
                local_pos = m_alias.start()
                norm_window = nc[max(0, local_pos - 45): min(len(nc), local_pos + len(na) + 45)]
                qmatches = _iter_qty_matches(norm_window)
                pack_units = {"kg", "kgs", "kilo", "kilogram", "kilograms", "litre", "litres", "liter", "liters", "लिटर", "किलो"}
                explicit = [qm for qm in qmatches if qm.group(2).lower() not in pack_units]
                qty_conflict = len({int(qm.group(1)) for qm in explicit if int(qm.group(1)) > 0}) > 1
                if qty_conflict:
                    notes.append("QUANTITY_CONFLICT")
                qm = explicit[-1] if explicit else (qmatches[-1] if qmatches else None)
                clause_neg = bool(NEGATION_RE.search(nc) or NEGATION_RE.search(raw_chunk))
                raw_unit = qm.group(2) if qm else row.unit
                unit_norm = normalize_unit(raw_unit)
                negative = False
                if qm:
                    if int(qm.group(1)) <= 0:
                        negative = True
                    elif re.search(
                        rf"(?<!\w)-\s*{re.escape(qm.group(1))}\s*{re.escape(raw_unit)}",
                        raw_chunk,
                        re.IGNORECASE,
                    ):
                        negative = True
                qty = None if (negative or qty_conflict) else (int(qm.group(1)) if qm else None)
                items.append({"sku_candidate": row.sku, "description": alias,
                              "product_description": alias,
                              "requested_quantity": qty,
                              "unit": unit_norm,
                              "raw_unit": raw_unit,
                              "negated": clause_neg or has_doc_negation,
                              "quantity_conflict": qty_conflict,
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
            if matched_row:
                break
        if len(items) >= 5:
            break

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
