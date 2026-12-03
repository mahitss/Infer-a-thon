"""Audio result contracts. Real transcription requires a verified SIE capability."""
from __future__ import annotations

import re
from dataclasses import dataclass

MAX_AUDIO_BYTES = 16 * 1024 * 1024
MAX_DURATION_S = 120


@dataclass(frozen=True)
class TranscriptionResult:
    text: str
    language: str
    mode: str
    authoritative: bool
    metadata: dict

    def to_dict(self):
        return {"text": self.text, "language": self.language, "mode": self.mode,
                "authoritative": self.authoritative, "metadata": self.metadata}


@dataclass(frozen=True)
class OfflineTranscript:
    """Fixture transcript used only in OFFLINE_TEST mode."""

    text: str
    language: str = "en"

    def to_result(self):
        return TranscriptionResult(self.text, self.language, "OFFLINE_TEST", False,
                                   {"source": "SYNTHETIC_FIXTURE", "note": "not live inference"})


def validate_audio(content: bytes, filename: str) -> None:
    if not isinstance(content, bytes) or not content:
        raise ValueError("empty audio")
    if len(content) > MAX_AUDIO_BYTES:
        raise ValueError("audio exceeds size limit")
    ok = content[:4] == b"RIFF" and content[8:12] == b"WAVE" or content[:3] == b"ID3" or content[:2] in (b"Og", b"\xff\xfb", b"\xff\xf3")
    if not ok:
        raise ValueError("unsupported audio content")
    if not re.search(r"\.(wav|mp3|ogg|m4a)$", filename or "", re.IGNORECASE):
        raise ValueError("audio extension mismatch")
    # Duration is enforced by metadata when available; header-only fixtures are bounded by size.
