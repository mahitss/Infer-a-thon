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
    is_wav = content[:4] == b"RIFF" and len(content) >= 12 and content[8:12] == b"WAVE"
    is_mp3 = content[:3] == b"ID3" or content[:2] in (b"\xff\xfb", b"\xff\xf3")
    is_ogg = content[:4] == b"OggS" or content[:2] == b"Og"
    is_m4a = len(content) >= 12 and content[4:8] == b"ftyp"
    if not (is_wav or is_mp3 or is_ogg or is_m4a):
        raise ValueError("unsupported audio content")
    ext = (filename or "").lower()
    if not re.search(r"\.(wav|mp3|ogg|oga|m4a)$", ext, re.IGNORECASE):
        raise ValueError("audio extension mismatch")
    if (is_wav and not ext.endswith(".wav")) or (is_mp3 and not ext.endswith(".mp3")) or (
        is_ogg and not ext.endswith((".ogg", ".oga"))
    ) or (is_m4a and not ext.endswith(".m4a")):
        raise ValueError("audio extension/header mismatch")
    if is_wav and len(content) >= 44 and content[12:16] == b"fmt ":
        byte_rate = int.from_bytes(content[28:32], "little")
        data_pos = content.find(b"data", 12)
        if byte_rate > 0 and data_pos >= 0 and data_pos + 8 <= len(content):
            data_size = int.from_bytes(content[data_pos + 4: data_pos + 8], "little")
            if data_size / byte_rate > MAX_DURATION_S:
                raise ValueError("audio duration exceeds limit")
