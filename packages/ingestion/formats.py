"""Format detection by content, not extension alone."""
from __future__ import annotations

import re
from pathlib import Path

TEXT_EXT = {".txt", ".text", ".csv"}
AUDIO_EXT = {".ogg", ".oga", ".m4a", ".mp3", ".wav"}
IMAGE_EXT = {".jpg", ".jpeg", ".png", ".webp"}
PDF_EXT = {".pdf"}


def detect_format(filename: str, content: bytes) -> str:
    ext = Path(filename or "").suffix.lower()
    if content.startswith(b"%PDF-"):
        return "pdf"
    if content.startswith(b"\xff\xd8\xff"):
        return "image"
    if content[:8] == b"\x89PNG\r\n\x1a\n":
        return "image"
    if content[:4] == b"RIFF" and content[8:12] == b"WAVE":
        return "audio"
    if content[:3] == b"ID3" or content[:2] in (b"Og", b"\xff\xfb", b"\xff\xf3"):
        return "audio"
    try:
        content.decode("utf-8")
    except UnicodeDecodeError:
        return "invalid"
    if ext in TEXT_EXT or ext in AUDIO_EXT or ext in IMAGE_EXT or ext in PDF_EXT:
        return {"pdf": "pdf", "audio": "audio", "image": "image"}.get(ext, "text")
    return "text"


def sniff_mime(fmt: str) -> str:
    return {"text": "text/plain; charset=utf-8", "audio": "audio/octet-stream",
            "image": "image/octet-stream", "pdf": "application/pdf",
            "invalid": "application/octet-stream"}.get(fmt, "application/octet-stream")
