"""Evidence ingestion and format detection."""
from .evidence import EvidenceAsset, EvidenceStore
from .formats import detect_format

__all__ = ["EvidenceAsset", "EvidenceStore", "detect_format"]
