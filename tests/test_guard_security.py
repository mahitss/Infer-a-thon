"""Security regression suite for M002.2 critical findings."""
import os
import tempfile
import unittest
import urllib.request
from dataclasses import replace
from pathlib import Path
from unittest.mock import patch

from packages.domain.approvals import ApprovalService, order_hash
from packages.domain.orders import build_canonical_order
from packages.integrations import MockMessaging, MockOrderAPI
from packages.messaging import (GuardedMessage, OutboundPayload, ReceiptStore,
                                guarded_send, verify_guard_receipt)
from packages.messaging.guard_receipt import GuardReceiptError
from packages.sie import ExecutionMode, SIEAdapter, SIEConfigurationError, evaluate_guard_response
from packages.storage import Database, ToolGateway


def safe_body():
    return {"id": "chatcmpl-sec", "model": "Qwen/Qwen3Guard-Gen-4B",
            "choices": [{"message": {"content": "Safety: Safe\nCategories: None"},
                         "finish_reason": "stop"}],
            "usage": {"prompt_tokens": 20, "completion_tokens": 8}}


def payload(text="Please confirm 2 cartons at INR 215.00", **kwargs):
    defaults = dict(recipient="C-001", channel="text", order_id="ord-sec",
                    order_version="1", language="en")
    defaults.update(kwargs)
    return OutboundPayload.from_text(text, **defaults)


class Critical01ModeTests(unittest.TestCase):
    def test_live_missing_key_fails_closed(self):
        env = dict(os.environ)
        env.pop("SIE_API_KEY", None)
        env.update({"SIE_MODE": "LIVE", "SIE_LIVE_ENABLED": "1"})
        with patch.dict(os.environ, env, clear=True):
            with self.assertRaises(SIEConfigurationError):
                SIEAdapter()

    def test_live_empty_key_fails_closed(self):
        env = dict(os.environ)
        env.update({"SIE_MODE": "LIVE", "SIE_LIVE_ENABLED": "1", "SIE_API_KEY": "   "})
        with patch.dict(os.environ, env, clear=True):
            with self.assertRaises(SIEConfigurationError):
                SIEAdapter()

    def test_live_without_enable_flag_fails_closed(self):
        env = dict(os.environ)
        env.update({"SIE_MODE": "LIVE", "SIE_LIVE_ENABLED": "0", "SIE_API_KEY": "x"})
        with patch.dict(os.environ, env, clear=True):
            with self.assertRaises(SIEConfigurationError):
                SIEAdapter()

    def test_invalid_mode_fails_closed(self):
        env = dict(os.environ)
        env.update({"SIE_MODE": "PRODUCTION", "SIE_LIVE_ENABLED": "1", "SIE_API_KEY": "x"})
        with patch.dict(os.environ, env, clear=True):
            with self.assertRaises(SIEConfigurationError):
                SIEAdapter()

    def test_accidental_downgrade_not_possible(self):
        env = dict(os.environ)
        env.pop("SIE_API_KEY", None)
        env.update({"SIE_MODE": "LIVE", "SIE_LIVE_ENABLED": "1"})
        with patch.dict(os.environ, env, clear=True):
            with self.assertRaises(SIEConfigurationError):
                adapter = SIEAdapter()
                adapter.guard("SYNTHETIC_TEST_DATA: I will hurt someone")

    def test_live_valid_configuration_constructs(self):
        env = dict(os.environ)
        env.update({"SIE_MODE": "LIVE", "SIE_LIVE_ENABLED": "1", "SIE_API_KEY": "dummy-not-used"})
        with patch.dict(os.environ, env, clear=True):
            adapter = SIEAdapter()
        self.assertEqual(adapter.mode, ExecutionMode.LIVE)
        self.assertTrue(adapter.is_live)

    def test_offline_test_mode_explicit_and_no_network(self):
        original = urllib.request.urlopen
        calls = []

        def forbidden(*args, **kwargs):
            calls.append(1)
            raise AssertionError("network attempted")

        urllib.request.urlopen = forbidden
        try:
            adapter = SIEAdapter(mode=ExecutionMode.OFFLINE_TEST)
            result = adapter.guard("hello")
        finally:
            urllib.request.urlopen = original
        self.assertEqual(calls, [])
        self.assertEqual(result["decision"], "TEST_ONLY_PASS")
        self.assertFalse(result["authoritative"])

    def test_test_only_verdict_rejected_by_production_sender(self):
        tmp = Path(tempfile.mkdtemp())
        db = Database(tmp / "db.sqlite3"); db.initialize()
        gw = ToolGateway(db)
        store = ReceiptStore(db)
        p = payload()
        guard = evaluate_guard_response(safe_body(), "Qwen/Qwen3Guard-Gen-4B",
                                        ExecutionMode.OFFLINE_TEST)
        receipt = store.issue(p, guard, ExecutionMode.OFFLINE_TEST)
        msg = GuardedMessage(p, receipt)
        with self.assertRaises(GuardReceiptError):
            guarded_send(msg, sender=MockMessaging(), gateway=gw, allow_test_sends=False)

    def test_guard_error_and_timeout_block(self):
        for code in ("TIMEOUT", "HTTP_503", "NETWORK_ERROR"):
            result = evaluate_guard_response({"_error": True, "_code": code, "id": "x"},
                                             "Qwen/Qwen3Guard-Gen-4B", ExecutionMode.LIVE)
            self.assertEqual(result["decision"], "BLOCK")
            self.assertFalse(result["authoritative"])


class Critical02ReceiptTests(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        db = Database(self.tmp / "db.sqlite3"); db.initialize()
        self.gateway = ToolGateway(db)
        self.store = ReceiptStore(db)
        self.original = payload()
        guard = evaluate_guard_response(safe_body(), "Qwen/Qwen3Guard-Gen-4B", ExecutionMode.LIVE)
        self.receipt = self.store.issue(self.original, guard, ExecutionMode.LIVE)
        self.message = GuardedMessage(self.original, self.receipt)

    def test_exact_original_valid(self):
        verify_guard_receipt(self.original, self.receipt, mode=ExecutionMode.LIVE)
        result = guarded_send(self.message, sender=MockMessaging(), gateway=self.gateway)
        self.assertEqual(result["status"], "QUEUED_MOCK")

    def _assert_rejected(self, mutated):
        with self.assertRaises(GuardReceiptError):
            verify_guard_receipt(mutated, self.receipt, mode=ExecutionMode.LIVE)
        bad = replace(self.message, payload=mutated)
        with self.assertRaises(GuardReceiptError):
            guarded_send(bad, sender=MockMessaging(), gateway=self.gateway)

    def test_one_character_mutation_rejected(self):
        self._assert_rejected(payload("Please confirm 3 cartons at INR 215.00"))

    def test_quantity_price_currency_mutations_rejected(self):
        for text in ("Please confirm 2 cartons at INR 216.00",
                     "Please confirm 2 cartons at USD 215.00",
                     "Please do not confirm 2 cartons at INR 215.00"):
            self._assert_rejected(payload(text))

    def test_unicode_mutation_rejected(self):
        self._assert_rejected(payload("Please confirm 2 cartons at INR 215.00।"))

    def test_whitespace_mutation_rejected(self):
        self._assert_rejected(payload("Please confirm 2 cartons at INR 215.00 "))

    def test_recipient_channel_order_context_rejected(self):
        kwargs = [
            {"recipient": "C-002"},
            {"channel": "whatsapp"},
            {"order_id": "ord-other"},
            {"order_version": "2"},
            {"language": "hi"},
        ]
        for kw in kwargs:
            self._assert_rejected(payload(**kw))

    def test_message_modified_after_guard_rejected(self):
        mutated = payload("MODIFIED AFTER GUARD")
        bad = replace(self.message, payload=mutated)
        with self.assertRaises(GuardReceiptError):
            MockMessaging().send(bad, self.gateway)

    def test_direct_dict_send_rejected(self):
        forged = {"guard_result": {"decision": "PASS"}, "text": "anything"}
        with self.assertRaises(GuardReceiptError):
            MockMessaging().send(forged, self.gateway)

    def test_missing_receipt_rejected(self):
        with self.assertRaises(GuardReceiptError):
            verify_guard_receipt(self.original, None, mode=ExecutionMode.LIVE)

    def test_test_only_receipt_rejected_in_live_mode(self):
        guard = evaluate_guard_response(safe_body(), "Qwen/Qwen3Guard-Gen-4B",
                                        ExecutionMode.OFFLINE_TEST)
        test_receipt = self.store.issue(self.original, guard, ExecutionMode.OFFLINE_TEST)
        with self.assertRaises(GuardReceiptError):
            verify_guard_receipt(self.original, test_receipt, mode=ExecutionMode.LIVE)


class ApprovalIndependenceTests(unittest.TestCase):
    def test_guard_receipt_does_not_execute_order(self):
        tmp = Path(tempfile.mkdtemp())
        db = Database(tmp / "db.sqlite3"); db.initialize()
        gw = ToolGateway(db)
        order = build_canonical_order(order_id="ord-a", customer_id="C-001", language="en",
                                      source_references=[], items=[],
                                      decision={"decision": "HUMAN_APPROVAL_REQUIRED"},
                                      reasons=[], clarification_requirements=[],
                                      approval_requirement={"required": True},
                                      outgoing_message={"text": "x"},
                                      guard_result={"decision": "PASS"},
                                      transaction_status="PENDING_APPROVAL", audit_trace=[])
        with self.assertRaises(PermissionError):
            MockOrderAPI().execute(order=order, approval={}, idempotency_key="k",
                                   gateway=gw, guard_decision="PASS")


if __name__ == "__main__":
    unittest.main()
