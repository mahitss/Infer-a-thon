"""Five-stage deterministic matcher with abstention."""
from __future__ import annotations

from dataclasses import dataclass, field

from packages.domain.catalogue import Catalogue

CONFIRM_THRESHOLD = 0.80
AMBIGUITY_GAP = 0.15
LOW_THRESHOLD = 0.50


@dataclass
class MatchResult:
    outcome: str
    candidates: list = field(default_factory=list)
    confidence_band: str = "LOW"
    explanation: str = ""
    sku: str = None

    @property
    def confidence_category(self) -> str:
        """Evidence-backed band derived from benchmark-observed score ranges.

        These are ranking categories, not calibrated probabilities.
        """
        if self.outcome in ("INVALID_INPUT", "NO_MATCH"):
            return self.outcome
        if self.outcome == "MULTIPLE_CANDIDATES":
            return "AMBIGUOUS"
        if not self.candidates:
            return "NO_MATCH"
        score = self.candidates[0]["score"]
        if self.outcome == "MATCH_CONFIRMED":
            return "EXACT_MATCH" if score >= 1.0 else "HIGH_CONFIDENCE_CANDIDATE"
        if score >= LOW_THRESHOLD:
            return "REVIEW_REQUIRED"
        return "NO_MATCH"

    def to_dict(self) -> dict:
        return {"match_result": self.outcome, "candidates": self.candidates,
                "confidence_band": self.confidence_band,
                "confidence_category": self.confidence_category,
                "explanation": self.explanation, "sku": self.sku}


class Matcher:
    def __init__(self, catalogue: Catalogue = None):
        self.catalogue = catalogue or Catalogue()

    def match(self, description: str) -> MatchResult:
        if not isinstance(description, str) or not description.strip():
            return MatchResult("INVALID_INPUT", explanation="Empty description")
        candidates = [{"sku": c["sku"], "score": c["score"], "alias": c["alias"]}
                      for c in self.catalogue.search(description)]
        if not candidates:
            return MatchResult("NO_MATCH", explanation="No catalogue candidate", confidence_band="LOW")
        top = candidates[0]
        second = candidates[1] if len(candidates) > 1 else None
        band = "HIGH" if top["score"] >= CONFIRM_THRESHOLD else (
            "MEDIUM" if top["score"] >= LOW_THRESHOLD else "LOW")
        if second and abs(top["score"] - second["score"]) < AMBIGUITY_GAP and second["score"] >= LOW_THRESHOLD:
            return MatchResult("MULTIPLE_CANDIDATES", candidates=candidates[:3],
                               confidence_band=band,
                               explanation="Top candidates are too close to choose safely")
        if top["score"] < LOW_THRESHOLD:
            return MatchResult("LOW_CONFIDENCE", candidates=candidates[:3],
                               confidence_band=band,
                               explanation="Below accepted confidence band")
        if band != "HIGH":
            return MatchResult("LOW_CONFIDENCE", candidates=candidates[:3], confidence_band=band,
                               explanation="Provisional match requires human confirmation")
        return MatchResult("MATCH_CONFIRMED", candidates=candidates[:3], confidence_band=band,
                           explanation="Exact or strong alias match with deterministic checks",
                           sku=top["sku"])
