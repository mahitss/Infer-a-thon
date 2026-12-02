"""M002.6 integrated workflow regression tests (all offline, synthetic)."""
import tempfile
import threading
import unittest
from pathlib import Path

from packages.domain.approvals import ApprovalService, order_hash
from packages.domain.lifecycle import (LifecycleError, advance, validate_transition)
from packages.integrations import MockOrderAPI
from packages.matching import Matcher
from packages.storage import Database, ToolGateway


class LifecycleTests(unittest.TestCase):
    def test_authoritative_forward_path(self):
        history = ["RECEIVED"]
        for state in ("EVIDENCE_STORED", "FORMAT_IDENTIFIED", "CONTENT_EXTRACTED",
                      "FIELDS_VALIDATED", "CUSTOMER_RESOLVED", "PRODUCTS_MATCHED",
                      "RULES_EVALUATED", "DECISION_MADE", "HUMAN_APPROVAL_REQUIRED",
                      "APPROVED", "GUARDED", "EXECUTED_MOCK", "COMPLETED"):
            history = advance(history, state)
        self.assertEqual(history[-1], "COMPLETED")
        self.assertEqual(len(history), 14)

    def test_cannot_skip_required_states(self):
        with self.assertRaises(LifecycleError):
            validate_transition("RECEIVED", "EXECUTED_MOCK")
        with self.assertRaises(LifecycleError):
            validate_transition("HUMAN_APPROVAL_REQUIRED", "EXECUTED_MOCK")
        with self.assertRaises(LifecycleError):
            validate_transition("APPROVED", "COMPLETED")

    def test_terminal_states_are_final(self):
        for terminal in ("COMPLETED", "FAILED", "REJECTED"):
            with self.assertRaises(LifecycleError):
                validate_transition(terminal, "APPROVED")

    def test_must_begin_at_received(self):
        with self.assertRaises(LifecycleError):
            advance([], "APPROVED")

    def test_invalid_state_name_rejected(self):
        with self.assertRaises(LifecycleError):
            validate_transition("RECEIVED", "MAGIC_DONE")


class DuplicateExecutionTests(unittest.TestCase):
    def setUp(self):
        tmp = Path(tempfile.mkdtemp())
        self.db = Database(tmp / "db.sqlite3")
        self.db.initialize()
        self.gateway = ToolGateway(self.db)
        self.service = ApprovalService()
        self.order = {"order_id": "ord-once", "decision": "HUMAN_APPROVAL_REQUIRED",
                      "items": [], "total": {"amount_minor": 100}}
        self.service.request("apr-1", "ord-once", self.order)
        self.service.approve("apr-1", "operator")
        self.gateway.save_approval(self.service.get("apr-1"))
        self.approval = self.service.get("apr-1")

    def _execute(self, key):
        return MockOrderAPI().execute(order=self.order, approval=self.approval,
                                      idempotency_key=key, gateway=self.gateway,
                                      guard_decision="PASS")

    def test_same_order_different_keys_executes_once(self):
        first = self._execute("key-1")
        second = self._execute("key-2")
        self.assertEqual(first["txn_id"], second["txn_id"])
        with self.db.connect() as conn:
            count = conn.execute("SELECT COUNT(*) FROM mock_transaction WHERE order_id=?",
                                 ("ord-once",)).fetchone()[0]
        self.assertEqual(count, 1)

    def test_concurrent_execution_creates_one_transaction(self):
        results = []
        errors = []
        barrier = threading.Barrier(4)

        def attempt(i):
            try:
                barrier.wait()
                results.append(self._execute(f"concurrent-{i}"))
            except Exception as exc:
                errors.append(type(exc).__name__)

        threads = [threading.Thread(target=attempt, args=(i,)) for i in range(4)]
        for t in threads:
            t.start()
        for t in threads:
            t.join()
        self.assertFalse(errors)
        self.assertEqual(len({r["txn_id"] for r in results}), 1)
        with self.db.connect() as conn:
            count = conn.execute("SELECT COUNT(*) FROM mock_transaction WHERE order_id=?",
                                 ("ord-once",)).fetchone()[0]
        self.assertEqual(count, 1)

    def test_modified_order_cannot_reuse_approval(self):
        tampered = dict(self.order, total={"amount_minor": 999999})
        with self.assertRaises(PermissionError):
            MockOrderAPI().execute(order=tampered, approval=self.approval,
                                   idempotency_key="tamper", gateway=self.gateway,
                                   guard_decision="PASS")


class ConfidenceSemanticsTests(unittest.TestCase):
    def test_exact_and_ambiguous_bands(self):
        matcher = Matcher()
        exact = matcher.match("maggi 12 wala box")
        self.assertEqual(exact.confidence_category, "EXACT_MATCH")
        ambiguous = matcher.match("the usual atta")
        self.assertIn(ambiguous.confidence_category,
                      ("REVIEW_REQUIRED", "AMBIGUOUS", "NO_MATCH"))
        self.assertIn("confidence_category", exact.to_dict())
        # Ranking scores are not presented as calibrated probabilities.
        self.assertNotIn("probability", exact.to_dict())

    def test_unknown_sku_abstains(self):
        result = Matcher().match("zzzz nonexistent product 999")
        self.assertIn(result.confidence_category, ("NO_MATCH", "REVIEW_REQUIRED"))
        self.assertNotEqual(result.sku, "SK-UNKNOWN")


class SafeRenderingTests(unittest.TestCase):
    def test_ui_does_not_use_innerhtml_for_untrusted_data(self):
        root = Path(__file__).resolve().parents[1]
        js = (root / "apps" / "b2b_order_desk" / "static" / "app.js").read_text(encoding="utf-8")
        self.assertNotIn(".innerHTML = '<tr>", js)
        self.assertIn("replaceChildren()", js)
        self.assertIn("textContent", js)


if __name__ == "__main__":
    unittest.main()
