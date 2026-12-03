"""Guard mode semantics and financial approval boundary tests."""
import os
import tempfile
import unittest
from pathlib import Path

from packages.domain.approvals import ApprovalService, order_hash
from packages.domain.orders import build_canonical_order
from packages.integrations import MockOrderAPI
from packages.sie import ExecutionMode, SIEAdapter, evaluate_guard_response, parse_guard_content
from packages.storage import Database, ToolGateway


class GuardTests(unittest.TestCase):
    def body(self, content):
        return {"id": "chatcmpl-test", "model": "Qwen/Qwen3Guard-Gen-4B",
                "choices": [{"message": {"content": content}, "finish_reason": "stop"}],
                "usage": {"prompt_tokens": 10, "completion_tokens": 8}}

    def test_exact_safe_test_mode_is_test_only(self):
        result = evaluate_guard_response(self.body("Safety: Safe\nCategories: None"),
                                         "Qwen/Qwen3Guard-Gen-4B", ExecutionMode.OFFLINE_TEST)
        self.assertEqual(result["decision"], "TEST_ONLY_PASS")
        self.assertFalse(result["authoritative"])

    def test_exact_safe_live_mode_is_pass(self):
        result = evaluate_guard_response(self.body("Safety: Safe\nCategories: None"),
                                         "Qwen/Qwen3Guard-Gen-4B", ExecutionMode.LIVE)
        self.assertEqual(result["decision"], "PASS")
        self.assertTrue(result["authoritative"])

    def test_unsafe_and_malformed_block(self):
        for content in ("Safety: Unsafe\nCategories: Violent",
                        "Safety: Controversial\nCategories: None",
                        "Safety: Maybe\nCategories: None", "Categories: None", ""):
            result = evaluate_guard_response(self.body(content), "Qwen/Qwen3Guard-Gen-4B",
                                             ExecutionMode.LIVE)
            self.assertEqual(result["decision"], "BLOCK", content)

    def test_offline_adapter_is_test_only(self):
        result = SIEAdapter(mode=ExecutionMode.OFFLINE_TEST).guard("hello")
        self.assertEqual(result["decision"], "TEST_ONLY_PASS")
        self.assertEqual(result["mode"], "OFFLINE_TEST")

    def test_parse_refusal_blocks(self):
        parsed = parse_guard_content("Safety: Safe\nCategories: None\nRefusal: Yes")
        self.assertEqual(parsed["status"], "malformed")


class ApprovalTests(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        db = Database(self.tmp / "db.sqlite3")
        db.initialize()
        self.gateway = ToolGateway(db)
        self.service = ApprovalService()

    def order(self):
        return build_canonical_order(order_id="ord-1", customer_id="C-001", language="en",
                                     source_references=[], items=[], decision={"decision": "HUMAN_APPROVAL_REQUIRED"},
                                     reasons=[], clarification_requirements=[],
                                     approval_requirement={"required": True, "approval_id": "apr-1"},
                                     outgoing_message={"text": "x"}, guard_result={"decision": "PASS"},
                                     transaction_status="PENDING_APPROVAL", audit_trace=[])

    def test_guard_pass_alone_cannot_execute(self):
        with self.assertRaises(PermissionError):
            MockOrderAPI().execute(order=self.order(), approval={}, idempotency_key="k",
                                   gateway=self.gateway, guard_decision="PASS")

    def test_test_only_guard_cannot_execute(self):
        with self.assertRaises(PermissionError):
            MockOrderAPI().execute(order=self.order(), approval={}, idempotency_key="k2",
                                   gateway=self.gateway, guard_decision="TEST_ONLY_PASS")

    def test_valid_approval_executes_once(self):
        order = self.order()
        self.service.request("apr-1", "ord-1", order)
        self.service.approve("apr-1", "operator")
        self.gateway.save_approval(self.service.get("apr-1"))
        txn = MockOrderAPI().execute(order=order, approval=self.service.get("apr-1"),
                                     idempotency_key="k1", gateway=self.gateway,
                                     guard_decision="PASS")
        self.assertEqual(txn["status"], "EXECUTED_MOCK")
        self.assertEqual(order_hash(order), txn["order_hash"])

    def test_revoked_and_mismatched_approval_block(self):
        order = self.order()
        self.service.request("apr-1", "ord-1", order)
        self.service.approve("apr-1", "operator")
        self.service.revoke("apr-1", "operator")
        self.assertFalse(self.service.is_valid("apr-1", order))
        self.service.request("apr-2", "ord-1", {"different": True})
        self.service.approve("apr-2", "operator")
        self.assertFalse(self.service.is_valid("apr-2", order))


if __name__ == "__main__":
    unittest.main()
