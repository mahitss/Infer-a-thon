"""Outbound pipeline: policy -> exact-byte Guard -> bound receipt -> verified send."""
from __future__ import annotations

from packages.sie.modes import ExecutionMode

from .guard_receipt import (GuardedMessage, GuardReceipt, GuardReceiptError, OutboundPayload,
                            create_guard_receipt, verify_guard_receipt)
from .templates import verify_parity


class OutboundBlocked(Exception):
    pass


def prepare_outbound(*, text: str, recipient: str, channel: str, order_id: str,
                     order_version: str, language: str, canonical_values: dict,
                     adapter, deterministic_policy_ok: bool = True) -> GuardedMessage:
    """Validate once and return an immutable, Guard-bound message."""
    if not deterministic_policy_ok:
        raise OutboundBlocked("POLICY_VALIDATION_FAILED")
    if not verify_parity(text, canonical_values):
        raise OutboundBlocked("VALUE_PARITY_FAILED")
    payload = OutboundPayload.from_text(
        text, recipient=recipient, channel=channel, order_id=order_id,
        order_version=order_version, language=language)
    guard_result = adapter.guard(payload.text())
    receipt = create_guard_receipt(payload, guard_result, adapter.mode)
    # Re-verify immediately after creation (TOCTOU check before any send).
    verify_guard_receipt(payload, receipt, mode=adapter.mode,
                         allow_test_sends=(adapter.mode == ExecutionMode.OFFLINE_TEST))
    return GuardedMessage(payload=payload, receipt=receipt)


def guarded_send(message: GuardedMessage, *, sender, gateway,
                 allow_test_sends: bool = False) -> dict:
    """Verify the exact payload again, then send those exact bytes via the mock sender."""
    if not isinstance(message, GuardedMessage):
        raise OutboundBlocked("UNGUARDED_MESSAGE")
    mode = ExecutionMode(message.receipt.mode)
    verify_guard_receipt(message.payload, message.receipt, mode=mode,
                         allow_test_sends=allow_test_sends)
    return sender.send(message, gateway, allow_test_sends=allow_test_sends)
