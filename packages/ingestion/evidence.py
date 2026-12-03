"""Immutable evidence vault with SHA-256 provenance."""
from __future__ import annotations

import hashlib
import json
import re
import uuid
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

from .formats import detect_format, sniff_mime

MAX_BYTES = 16 * 1024 * 1024


@dataclass(frozen=True)
class EvidenceAsset:
    evidence_id: str
    sha256: str
    mime: str
    format: str
    channel: str
    storage_key: str
    size_bytes: int
    acquired_at: str
    metadata: dict

    def to_dict(self) -> dict:
        return {"evidence_id": self.evidence_id, "sha256": self.sha256, "mime": self.mime,
                "format": self.format, "channel": self.channel, "storage_key": self.storage_key,
                "size_bytes": self.size_bytes, "acquired_at": self.acquired_at,
                "metadata": self.metadata}


class EvidenceStore:
    def __init__(self, root):
        self.root = Path(root)
        self.root.mkdir(parents=True, exist_ok=True)

    def save(self, *, filename: str, content: bytes, channel: str,
             claimed_language: str = "en", metadata: dict = None) -> EvidenceAsset:
        if not isinstance(content, bytes):
            raise TypeError("content must be bytes")
        if len(content) > MAX_BYTES or len(content) == 0:
            raise ValueError("invalid evidence size")
        fmt = detect_format(filename, content)
        if fmt == "invalid":
            raise ValueError("unsupported or invalid evidence content")
        evidence_id = "ev-" + uuid.uuid4().hex[:12]
        digest = hashlib.sha256(content).hexdigest()
        safe = re.sub(r"[^A-Za-z0-9_.-]", "_", filename)[-60:]
        storage_key = evidence_id + "-" + safe
        path = self.root / storage_key
        path.write_bytes(content)
        return EvidenceAsset(evidence_id=evidence_id, sha256=digest, mime=sniff_mime(fmt),
                             format=fmt, channel=channel, storage_key=storage_key,
                             size_bytes=len(content),
                             acquired_at=datetime.now(timezone.utc).isoformat(),
                             metadata={"claimed_language": claimed_language,
                                       "original_filename": safe,
                                       "fixture_marker": (metadata or {}).get("fixture_marker", "SYNTHETIC_TEST_DATA"),
                                       **(metadata or {})})

    def save_derived(self, *, parent_evidence_id: str, parent_sha256: str,
                     text: str, derivation: str, claimed_language: str = "en") -> EvidenceAsset:
        """Persist extracted/transcribed derived text as separate evidence linked to source bytes."""
        raw_bytes = (text or "").encode("utf-8")
        evidence_id = "evd-" + uuid.uuid4().hex[:10]
        digest = hashlib.sha256(raw_bytes).hexdigest()
        storage_key = f"{evidence_id}-{derivation}.txt"
        path = self.root / storage_key
        path.write_bytes(raw_bytes)
        return EvidenceAsset(
            evidence_id=evidence_id, sha256=digest, mime="text/plain; charset=utf-8",
            format="derived_text", channel="derived", storage_key=storage_key,
            size_bytes=len(raw_bytes),
            acquired_at=datetime.now(timezone.utc).isoformat(),
            metadata={"parent_evidence_id": parent_evidence_id, "parent_sha256": parent_sha256,
                      "derivation": derivation, "claimed_language": claimed_language,
                      "fixture_marker": "SYNTHETIC_TEST_DATA"},
        )

    def read(self, asset) -> bytes:
        key = asset.storage_key if hasattr(asset, "storage_key") else asset["storage_key"]
        path = self.root / key
        if not str(path.resolve()).startswith(str(self.root.resolve())):
            raise PermissionError("path traversal blocked")
        return path.read_bytes()
