"""Message-bound Guard receipts with exact-byte integrity binding."""
from __future__ import annotations

import hashlib
import uuid
from dataclasses import dataclass
from datetime import datetime, timezone

from packages.sie.modes import ExecutionMode


@dataclass(frozen=True)
class OutboundPayload:
    """Immutable outbound payload. Bytes are canonical; no post-Guard mutation."""

    text_bytes: bytes
    recipient: str
    channel: str
    order_id: str
    order_version: str
    language: str

    def __post_init__(self):
        if not isinstance(self.text_bytes, bytes) or not self.text_bytes:
            raise ValueError("empty or non-bytes payload")
        if not self.recipient or not self.channel or not self.order_id:
            raise ValueError("recipient, channel and order_id are required")

    @classmethod
    def from_text(cls, text: str, *, recipient: str, channel: str, order_id: str,
                  order_version: str, language: str) -> "OutboundPayload":
        return cls(text.encode("utf-8"), recipient, channel, order_id, order_version, language)

    def text(self) -> str:
        return self.text_bytes.decode("utf-8")

    def digest(self) -> str:
        """Canonical SHA-256 over length-prefixed exact fields.

        No normalization is applied: punctuation, currency, quantities, negation,
        Unicode and whitespace are preserved exactly as sent.
        """
        h = hashlib.sha256()
        fields = (b"utf-8", self.text_bytes,
                  self.recipient.encode("utf-8"), self.channel.encode("utf-8"),
                  self.order_id.encode("utf-8"), self.order_version.encode("utf-8"),
                  self.language.encode("utf-8"))
        for field in fields:
            h.update(len(field).to_bytes(8, "big"))
            h.update(field)
        return h.hexdigest()


@dataclass(frozen=True)
class GuardReceipt:
    receipt_id: str
    mode: str
    decision: str
    reason: str
    verdict: str | None
    payload_digest: str
    model: str
    request_id: str | None
    issued_at: str
    authoritative: bool

    def to_dict(self) -> dict:
        return {"receipt_id": self.receipt_id, "mode": self.mode, "decision": self.decision,
                "reason": self.reason, "verdict": self.verdict,
                "payload_digest": self.payload_digest, "model": self.model,
                "request_id": self.request_id, "issued_at": self.issued_at,
                "authoritative": self.authoritative}


@dataclass(frozen=True)
class GuardedMessage:
    payload: OutboundPayload
    receipt: GuardReceipt


class GuardReceiptError(PermissionError):
    pass


def create_guard_receipt(payload: OutboundPayload, guard_result: dict,
                         mode: ExecutionMode) -> GuardReceipt:
    """Create a receipt only for a valid mode-specific Guard decision."""
    expected = "PASS" if mode == ExecutionMode.LIVE else "TEST_ONLY_PASS"
    if guard_result.get("decision") != expected:
        raise GuardReceiptError("guard did not authorize: " + str(guard_result.get("reason")))
    if mode == ExecutionMode.LIVE and not guard_result.get("authoritative"):
        raise GuardReceiptError("non-authoritative guard result in live mode")
    return GuardReceipt(
        receipt_id="grc-" + uuid.uuid4().hex[:10],
        mode=mode.value,
        decision=guard_result["decision"],
        reason=guard_result.get("reason", ""),
        verdict=guard_result.get("verdict"),
        payload_digest=payload.digest(),
        model=guard_result.get("model", ""),
        request_id=guard_result.get("request_id"),
        issued_at=datetime.now(timezone.utc).isoformat(),
        authoritative=bool(guard_result.get("authoritative")),
    )


def verify_guard_receipt(payload: OutboundPayload, receipt: GuardReceipt, *,
                         mode: ExecutionMode, allow_test_sends: bool = False) -> None:
    """Verify exact payload binding and mode authorization immediately before send."""
    if not isinstance(receipt, GuardReceipt):
        raise GuardReceiptError("missing or invalid guard receipt")
    if receipt.payload_digest != payload.digest():
        raise GuardReceiptError("message digest mismatch")
    if receipt.mode != mode.value:
        raise GuardReceiptError("guard receipt mode mismatch")
    if mode == ExecutionMode.LIVE:
        if receipt.decision != "PASS" or not receipt.authoritative:
            raise GuardReceiptError("no authoritative live guard PASS")
    else:
        if not allow_test_sends:
            raise GuardReceiptError("test-only guard result cannot authorize send")
        if receipt.decision != "TEST_ONLY_PASS" or receipt.authoritative:
            raise GuardReceiptError("invalid test guard receipt")
