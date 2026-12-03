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


def _jpeg_dimensions(content: bytes):
    idx = 2
    while idx + 9 < len(content):
        if content[idx] != 0xFF:
            break
        marker = content[idx + 1]
        if marker in (0xC0, 0xC1, 0xC2):
            h = int.from_bytes(content[idx + 5: idx + 7], "big")
            w = int.from_bytes(content[idx + 7: idx + 9], "big")
            return w, h
        if idx + 4 > len(content):
            break
        seg_len = int.from_bytes(content[idx + 2: idx + 4], "big")
        if seg_len < 2:
            break
        idx += 2 + seg_len
    return None


def validate_image(content: bytes, filename: str) -> None:
    if not isinstance(content, bytes) or not content:
        raise ValueError("empty image")
    if len(content) > MAX_IMAGE_BYTES:
        raise ValueError("image exceeds size limit")
    png = content[:8] == b"\x89PNG\r\n\x1a\n"
    jpeg = content[:3] == b"\xff\xd8\xff"
    webp = content[:4] == b"RIFF" and len(content) >= 12 and content[8:12] == b"WEBP"
    if not (png or jpeg or webp):
        raise ValueError("unsupported image content")
    ext = (filename or "").lower()
    if png and not ext.endswith(".png") or jpeg and not ext.endswith((".jpg", ".jpeg")) or webp and not ext.endswith(".webp"):
        raise ValueError("image extension mismatch")
    if png and len(content) >= 24 and content[12:16] == b"IHDR":
        width = int.from_bytes(content[16:20], "big")
        height = int.from_bytes(content[20:24], "big")
        if width <= 0 or height <= 0 or width > MAX_DIMENSION or height > MAX_DIMENSION:
            raise ValueError("PNG image exceeds pixel dimension limit")
    if jpeg:
        dims = _jpeg_dimensions(content)
        if dims and (dims[0] <= 0 or dims[1] <= 0 or dims[0] > MAX_DIMENSION or dims[1] > MAX_DIMENSION):
            raise ValueError("JPEG image exceeds pixel dimension limit")
