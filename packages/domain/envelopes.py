"""Every extracted field is an envelope with provenance and verification state."""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Optional

VERIFICATION_STATES = {"CANDIDATE", "DETERMINISTIC_VERIFIED", "HUMAN_CONFIRMED", "UNRESOLVED"}
CONFIDENCE_BANDS = {"HIGH", "MEDIUM", "LOW"}
EXTRACTION_METHODS = {"SIE_EXTRACT", "DETERMINISTIC", "MANUAL", "LEXICAL_BASELINE"}


@dataclass
class FieldEnvelope:
    value: Any
    type: str
    source_ref: str
    source_span: dict
    extraction_method: str
    verification_status: str = "CANDIDATE"
    confidence_band: Optional[str] = None
    metadata: dict = field(default_factory=dict)

    def validate(self) -> None:
        if self.verification_status not in VERIFICATION_STATES:
            raise ValueError("invalid verification status")
        if self.extraction_method not in EXTRACTION_METHODS:
            raise ValueError("invalid extraction method")
        if self.confidence_band is not None and self.confidence_band not in CONFIDENCE_BANDS:
            raise ValueError("invalid confidence band")
        if not isinstance(self.source_span, dict):
            raise ValueError("source_span must be an object")
        if not self.source_ref:
            raise ValueError("source_ref required")

    def to_dict(self) -> dict:
        self.validate()
        out = {"value": self.value, "type": self.type, "source_ref": self.source_ref,
               "source_span": self.source_span, "extraction_method": self.extraction_method,
               "verification_status": self.verification_status}
        if self.confidence_band is not None:
            out["confidence_band"] = self.confidence_band
        if self.metadata:
            out["metadata"] = self.metadata
        return out

    @classmethod
    def from_dict(cls, data: dict) -> "FieldEnvelope":
        return cls(value=data["value"], type=data["type"], source_ref=data["source_ref"],
                   source_span=data["source_span"], extraction_method=data["extraction_method"],
                   verification_status=data.get("verification_status", "CANDIDATE"),
                   confidence_band=data.get("confidence_band"), metadata=data.get("metadata", {}))
