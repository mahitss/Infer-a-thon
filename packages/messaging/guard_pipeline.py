"""Outbound pipeline: policy -> exact-byte Guard -> persistent receipt -> atomic send."""
from __future__ import annotations

from packages.sie.modes import ExecutionMode

from .guard_receipt import (GuardedMessage, GuardReceiptError, OutboundPayload,
                            verify_guard_receipt)
from .receipt_store import ReceiptStore
from .templates import verify_parity


class OutboundBlocked(Exception):
    pass


def prepare_outbound(*, text: str, recipient: str, channel: str, order_id: str,
                     order_version: str, language: str, canonical_values: dict,
                     adapter, receipt_store: ReceiptStore,
                     deterministic_policy_ok: bool = True) -> GuardedMessage:
    """Validate once and return an immutable, Guard-bound, server-issued message."""
    if not deterministic_policy_ok:
        raise OutboundBlocked("POLICY_VALIDATION_FAILED")
    if not verify_parity(text, canonical_values):
        raise OutboundBlocked("VALUE_PARITY_FAILED")
    payload = OutboundPayload.from_text(
        text, recipient=recipient, channel=channel, order_id=order_id,
        order_version=order_version, language=language)
    guard_result = adapter.guard(payload.text())
    receipt = receipt_store.issue(payload, guard_result, adapter.mode)
    message = GuardedMessage(payload=payload, receipt=receipt)
    verify_guard_receipt(payload, receipt, mode=adapter.mode,
                         allow_test_sends=(adapter.mode == ExecutionMode.OFFLINE_TEST))
    return message


def guarded_send(message: GuardedMessage, *, sender, gateway,
                 receipt_store: ReceiptStore = None,
                 allow_test_sends: bool = False) -> dict:
    """Atomically consume the receipt, re-verify exact bytes, then send once."""
    if not isinstance(message, GuardedMessage):
        raise OutboundBlocked("UNGUARDED_MESSAGE")
    store = receipt_store or ReceiptStore(gateway.db)
    mode = ExecutionMode(message.receipt.mode)
    verify_guard_receipt(message.payload, message.receipt, mode=mode,
                         allow_test_sends=allow_test_sends)
    store.consume(message.receipt, message.payload, mode)
    store.verify_consumed(message.receipt, message.payload, mode)
    return sender.send(message, gateway, receipt_store=store, allow_test_sends=allow_test_sends)
