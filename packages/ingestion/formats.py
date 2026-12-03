"""Strict content + extension consistency detection. Unrecognized or spoofed files return invalid."""
from __future__ import annotations

from pathlib import Path

TEXT_EXT = {".txt", ".text", ".csv"}
AUDIO_EXT = {".ogg", ".oga", ".m4a", ".mp3", ".wav"}
IMAGE_EXT = {".jpg", ".jpeg", ".png", ".webp"}
PDF_EXT = {".pdf"}
DISALLOWED_EXT = {".html", ".htm", ".exe", ".bat", ".cmd", ".ps1", ".sh", ".js", ".mjs", ".svg", ".dll"}


def detect_format(filename: str, content: bytes) -> str:
    if not isinstance(content, bytes) or not content:
        return "invalid"
    ext = Path(filename or "").suffix.lower()
    if ext in DISALLOWED_EXT:
        return "invalid"

    detected = None
    if content.startswith(b"%PDF-"):
        detected = "pdf"
        allowed_exts = PDF_EXT
    elif content.startswith(b"\xff\xd8\xff") or content[:8] == b"\x89PNG\r\n\x1a\n" or (
        content[:4] == b"RIFF" and len(content) >= 12 and content[8:12] == b"WEBP"
    ):
        detected = "image"
        allowed_exts = IMAGE_EXT
    elif (
        (content[:4] == b"RIFF" and len(content) >= 12 and content[8:12] == b"WAVE")
        or content[:3] == b"ID3"
        or content[:4] == b"OggS"
        or content[:2] in (b"Og", b"\xff\xfb", b"\xff\xf3")
        or (len(content) >= 12 and content[4:8] == b"ftyp")
    ):
        detected = "audio"
        allowed_exts = AUDIO_EXT

    if detected is not None:
        if ext and ext not in allowed_exts:
            return "invalid"
        return detected

    # Binary media/PDF extension without valid magic signature must fail closed.
    if ext in AUDIO_EXT or ext in IMAGE_EXT or ext in PDF_EXT:
        return "invalid"
    if ext and ext not in TEXT_EXT:
        return "invalid"
    try:
        content.decode("utf-8")
    except UnicodeDecodeError:
        return "invalid"
    return "text"


def sniff_mime(fmt: str) -> str:
    return {"text": "text/plain; charset=utf-8", "audio": "audio/octet-stream",
            "image": "image/octet-stream", "pdf": "application/pdf",
            "invalid": "application/octet-stream"}.get(fmt, "application/octet-stream")
