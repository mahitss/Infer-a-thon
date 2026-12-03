"""Image result contracts. Real OCR/vision requires a verified SIE capability."""
from __future__ import annotations

from dataclasses import dataclass

MAX_IMAGE_BYTES = 16 * 1024 * 1024
MAX_DIMENSION = 4096


@dataclass(frozen=True)
class ImageExtractionResult:
    text: str
    rows: list
    mode: str
    authoritative: bool
    metadata: dict

    def to_dict(self):
        return {"text": self.text, "rows": self.rows, "mode": self.mode,
                "authoritative": self.authoritative, "metadata": self.metadata}


@dataclass(frozen=True)
class OfflineRows:
    """Fixture rows used only in OFFLINE_TEST mode."""

    rows: list
    language: str = "en"

    def to_result(self):
        text = "\n".join(str(r.get("description", "")) for r in self.rows)
        return ImageExtractionResult(text, list(self.rows), "OFFLINE_TEST", False,
                                     {"source": "SYNTHETIC_FIXTURE", "note": "not live inference"})


def validate_image(content: bytes, filename: str) -> None:
    if not isinstance(content, bytes) or not content:
        raise ValueError("empty image")
    if len(content) > MAX_IMAGE_BYTES:
        raise ValueError("image exceeds size limit")
    png = content[:8] == b"\x89PNG\r\n\x1a\n"
    jpeg = content[:3] == b"\xff\xd8\xff"
    if not (png or jpeg):
        raise ValueError("unsupported image content")
    ext = (filename or "").lower()
    if png and not ext.endswith(".png") or jpeg and not ext.endswith((".jpg", ".jpeg")):
        raise ValueError("image extension mismatch")
