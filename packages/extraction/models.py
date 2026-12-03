"""Canonical extracted-field representation with provenance and state."""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Optional

STATES = {"EXPLICITLY_EXTRACTED", "NORMALIZED", "INFERRED", "UNRESOLVED", "VERIFIED"}


@dataclass
class ExtractedField:
    name: str
    value: Any
    field_type: str
    state: str = "EXPLICITLY_EXTRACTED"
    confidence: Optional[str] = None
    source_ref: str = ""
    span: dict = field(default_factory=dict)
    extraction_method: str = "DETERMINISTIC"
    raw: str = ""

    def __post_init__(self):
        if self.state not in STATES:
            raise ValueError("invalid extraction state")

    def to_dict(self) -> dict:
        return {"name": self.name, "value": self.value, "type": self.field_type,
                "state": self.state, "confidence": self.confidence,
                "source_ref": self.source_ref, "source_span": self.span,
                "extraction_method": self.extraction_method, "raw": self.raw}


@dataclass
class ExtractionBundle:
    source_ref: str
    original_text: str
    language: str
    fields: list = field(default_factory=list)
    items: list = field(default_factory=list)
    processing_status: str = "EXTRACTED"
    extraction_method: str = "DETERMINISTIC"
    notes: list = field(default_factory=list)

    def to_dict(self) -> dict:
        return {"source_ref": self.source_ref, "original_text": self.original_text,
                "language": self.language,
                "fields": [f.to_dict() if isinstance(f, ExtractedField) else f for f in self.fields],
                "items": self.items, "processing_status": self.processing_status,
                "extraction_method": self.extraction_method, "notes": list(self.notes)}
