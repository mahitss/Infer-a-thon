"""Persistent single-use receipt and concurrency regression tests."""
import tempfile
import threading
import unittest
from dataclasses import replace
from datetime import datetime, timedelta, timezone
from pathlib import Path

from packages.integrations import MockMessaging
from packages.messaging import (GuardedMessage, OutboundPayload, ReceiptStore,
                                guarded_send, verify_guard_receipt)
from packages.messaging.guard_receipt import GuardReceiptError
from packages.sie import ExecutionMode, evaluate_guard_response
from packages.storage import Database, ToolGateway


def safe_body():
    return {"id": "chatcmpl-replay", "model": "Qwen/Qwen3Guard-Gen-4B",
            "choices": [{"message": {"content": "Safety: Safe\nCategories: None"},
                         "finish_reason": "stop"}],
            "usage": {"prompt_tokens": 10, "completion_tokens": 8}}


def payload(text="Confirm 2 cartons at INR 215.00", **kwargs):
    defaults = dict(recipient="C-001", channel="text", order_id="ord-r",
                    order_version="1", language="en")
    defaults.update(kwargs)
    return OutboundPayload.from_text(text, **defaults)


def live_guard():
    return evaluate_guard_response(safe_body(), "Qwen/Qwen3Guard-Gen-4B", ExecutionMode.LIVE)


def test_guard():
    return evaluate_guard_response(safe_body(), "Qwen/Qwen3Guard-Gen-4B", ExecutionMode.OFFLINE_TEST)


class ReplayTests(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.db = Database(self.tmp / "db.sqlite3")
        self.db.initialize()
        self.gateway = ToolGateway(self.db)
        self.store = ReceiptStore(self.db)
        self.p = payload()
        self.receipt = self.store.issue(self.p, live_guard(), ExecutionMode.LIVE)
        self.message = GuardedMessage(self.p, self.receipt)

    def _send(self, message=None):
        return guarded_send(message or self.message, sender=MockMessaging(),
                            gateway=self.gateway, receipt_store=self.store)

    def test_exact_message_consumed_once(self):
        first = self._send()
        self.assertEqual(first["status"], "QUEUED_MOCK")
        self.assertEqual(self.store.get(self.receipt.receipt_id)["state"], "CONSUMED")
        with self.assertRaises(GuardReceiptError):
            self._send()

    def test_two_concurrent_attempts_only_one_succeeds(self):
        results = []
        errors = []
        barrier = threading.Barrier(2)

        def attempt():
            try:
                barrier.wait()
                results.append(self._send())
            except Exception as exc:
                errors.append(type(exc).__name__)

        threads = [threading.Thread(target=attempt) for _ in range(2)]
        for t in threads: t.start()
        for t in threads: t.join()
        self.assertEqual(len(results), 1)
        self.assertEqual(len(errors), 1)
        self.assertEqual(errors[0], "GuardReceiptError")

    def test_receipt_reuse_after_restart(self):
        self._send()
        new_store = ReceiptStore(self.db)
        with self.assertRaises(GuardReceiptError):
            guarded_send(self.message, sender=MockMessaging(), gateway=self.gateway,
                         receipt_store=new_store)

    def test_mutated_payloads_rejected(self):
        mutations = [
            payload("Confirm 3 cartons at INR 215.00"),
            payload("Confirm 2 cartons at INR 216.00"),
            payload("Confirm 2 cartons at USD 215.00"),
            payload("Please do not confirm 2 cartons at INR 215.00"),
            payload("Confirm 2 cartons at INR 215.00।"),
            payload("Confirm 2 cartons at INR 215.00 "),
            payload(recipient="C-002"),
            payload(channel="whatsapp"),
            payload(order_id="ord-other"),
            payload(order_version="2"),
            payload(language="hi"),
        ]
        for mutated in mutations:
            with self.assertRaises(GuardReceiptError):
                verify_guard_receipt(mutated, self.receipt, mode=ExecutionMode.LIVE)
            bad = replace(self.message, payload=mutated)
            with self.assertRaises(GuardReceiptError):
                self._send(bad)

    def test_unknown_and_forged_receipt_rejected(self):
        forged = replace(self.receipt, receipt_id="grc-forged")
        with self.assertRaises(GuardReceiptError):
            self.store.get("grc-unknown")
        with self.assertRaises(GuardReceiptError):
            guarded_send(GuardedMessage(self.p, forged), sender=MockMessaging(),
                         gateway=self.gateway, receipt_store=self.store)

    def test_expired_receipt_rejected(self):
        with self.db.connect() as conn:
            conn.execute("UPDATE guard_receipt SET expires_at=? WHERE receipt_id=?",
                         ((datetime.now(timezone.utc) - timedelta(seconds=1)).isoformat(),
                          self.receipt.receipt_id))
        with self.assertRaises(GuardReceiptError):
            self._send()

    def test_revoked_receipt_rejected(self):
        other = self.store.issue(payload(order_id="ord-revoked"), live_guard(), ExecutionMode.LIVE)
        self.store.revoke(other.receipt_id)
        message = GuardedMessage(payload(order_id="ord-revoked"), other)
        with self.assertRaises(GuardReceiptError):
            guarded_send(message, sender=MockMessaging(), gateway=self.gateway,
                         receipt_store=self.store)

    def test_test_only_receipt_cannot_authorize_live_send(self):
        test_receipt = self.store.issue(self.p, test_guard(), ExecutionMode.OFFLINE_TEST)
        with self.assertRaises(GuardReceiptError):
            guarded_send(GuardedMessage(self.p, test_receipt), sender=MockMessaging(),
                         gateway=self.gateway, receipt_store=self.store)

    def test_migration_idempotent_and_preserves_receipts(self):
        from packages.storage.migrations import migrate
        self._send()
        migrate(self.db)
        migrate(self.db)
        self.assertEqual(self.store.get(self.receipt.receipt_id)["state"], "CONSUMED")


if __name__ == "__main__":
    unittest.main()
