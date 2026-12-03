"""M002.7.1 Section C (Approval Consistency) and Section D (Agent Governance & Budgets) regression suite."""
from __future__ import annotations

import base64
import json
import os
import sqlite3
import tempfile
import threading
import time
import unittest
import urllib.error
import urllib.request
from datetime import datetime, timedelta, timezone
from http.server import ThreadingHTTPServer
from pathlib import Path

from apps.b2b_order_desk.auth import AuthManager
from apps.b2b_order_desk.context import build_context
from apps.b2b_order_desk.server import Handler
from packages.agent.tools import ToolRegistry
from packages.domain.approvals import ApprovalService, commercial_projection, order_hash
from packages.integrations import MockOrderAPI
from packages.sie.modes import ExecutionMode
from packages.storage import Database, ToolGateway


class ApprovalConsistencyTests(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        os.environ["ORDER_DESK_DB"] = str(self.tmp / "apr.sqlite3")
        os.environ["ORDER_DESK_EVIDENCE"] = str(self.tmp / "ev")
        self.ctx = build_context()
        self.op_token = "op-secret-" + "a" * 34
        self.view_token = "vw-secret-" + "b" * 34
        self.auth = AuthManager(operator_token=self.op_token, viewer_token=self.view_token)
        bound = type("H", (Handler,), {"ctx": self.ctx, "auth": self.auth})
        self.srv = ThreadingHTTPServer(("127.0.0.1", 0), bound)
        self.port = self.srv.server_address[1]
        bound.allowed_origin = f"http://127.0.0.1:{self.port}"
        threading.Thread(target=self.srv.serve_forever, daemon=True).start()
        _, lg = self._call("/api/v1/auth/login", {"token": self.op_token})
        self.op_sid = lg["session_id"]

    def tearDown(self):
        self.srv.shutdown()

    def _call(self, path, body=None, tok=None, method="POST"):
        hdrs = {"Content-Type": "application/json"}
        if tok:
            hdrs["Authorization"] = f"Bearer {tok}"
        data = json.dumps(body).encode() if body is not None else None
        req = urllib.request.Request(f"http://127.0.0.1:{self.port}{path}", data=data, headers=hdrs, method=method)
        try:
            with urllib.request.urlopen(req, timeout=10) as r:
                return r.status, json.loads(r.read().decode())
        except urllib.error.HTTPError as e:
            return e.code, json.loads(e.read().decode())

    def _submit_atta(self):
        txt = "Atta 5kg 2 bag"
        _, o = self._call("/api/v1/orders", {
            "filename": "o.txt", "content_b64": base64.b64encode(txt.encode()).decode(),
            "channel": "text", "language": "en", "sender_ref": "C-001", "text": txt,
        }, self.op_sid)
        return o

    def test_reg_c01_expired_approval_blocked_via_synthetic_clock_and_mock_api(self):
        svc = ApprovalService()
        t0 = datetime(2026, 12, 1, 12, 0, tzinfo=timezone.utc)
        order = {"order_id": "ord-exp", "items": [], "total": {"amount_minor": 100}}
        svc.request("apr-exp", "ord-exp", order, ttl_hours=1, now_dt=t0)
        svc.approve("apr-exp", "local-operator-1", now_dt=t0)
        self.ctx["gateway"].save_approval(svc.get("apr-exp"))
        self.assertTrue(svc.is_valid("apr-exp", order, now_dt=t0 + timedelta(minutes=30)))
        self.assertFalse(svc.is_valid("apr-exp", order, now_dt=t0 + timedelta(hours=2)))
        # Even directly against MockOrderAPI with synthetic clock past expiry:
        with self.assertRaises(PermissionError):
            MockOrderAPI().execute(
                order=order, approval=svc.get("apr-exp"), idempotency_key="k-exp",
                gateway=self.ctx["gateway"], guard_decision="PASS",
                now_dt=t0 + timedelta(hours=2),
            )
        # Also ttl_hours=-1 negative TTL rejected immediately
        svc.request("apr-neg-ttl", "ord-exp", order, ttl_hours=-1)
        with self.assertRaises(ValueError):
            svc.approve("apr-neg-ttl", "local-operator-1")

    def test_reg_c02_restart_invalidates_both_http_and_mock_api(self):
        o = self._submit_atta()
        oid = o["order_id"]
        aid = o["approval_requirement"]["approval_id"]
        self._call(f"/api/v1/orders/{oid}/approvals", {"action": "approve"}, self.op_sid)
        # Simulated server restart initializes a fresh Orchestrator/ApprovalService epoch on the same DB/gateway
        from packages.agent import Orchestrator
        self.ctx["orchestrator"] = Orchestrator(self.ctx["gateway"], self.ctx["evidence"], self.ctx["adapter"], receipt_store=self.ctx["receipts"])
        st, body = self._call(f"/api/v1/orders/{oid}/approvals", {"action": "execute", "idempotency_key": "k-post-rst"}, self.op_sid)
        self.assertEqual(st, 409)
        self.assertEqual(body["error"], "APPROVAL_UNAVAILABLE_AFTER_RESTART")
        # Direct MockOrderAPI on restarted gateway ALSO rejects stale pre-restart approval epoch
        with self.assertRaises(PermissionError):
            MockOrderAPI().execute(
                order=o["approval_requirement"]["bound_order"], approval={"approval_id": aid},
                idempotency_key="k-post-rst-direct", gateway=self.ctx["gateway"], guard_decision="PASS",
            )

    def test_reg_c03_payload_modification_after_approval_rejected_all_fields(self):
        o = self._submit_atta()
        oid = o["order_id"]
        self._call(f"/api/v1/orders/{oid}/approvals", {"action": "approve"}, self.op_sid)
        with self.ctx["db"].connect() as conn:
            orig_json = json.loads(conn.execute("SELECT canonical_json FROM orders WHERE order_id=?", (oid,)).fetchone()[0])
            for field, val in [
                ("total", {"amount_minor": 999999, "currency": "INR", "exponent": 2, "display": "INR 9999.99"}),
                ("customer_id", "C-999"),
                ("language", "hi"),
                ("items", [{"sku": "SN-RIC-010", "requested_quantity": 5, "unit": "bag", "price": {"amount_minor": 68000}}]),
            ]:
                tampered = json.loads(json.dumps(orig_json))
                tampered[field] = val
                conn.execute("UPDATE orders SET canonical_json=? WHERE order_id=?", (json.dumps(tampered), oid))
                conn.commit()
                st, err = self._call(f"/api/v1/orders/{oid}/approvals", {"action": "execute", "idempotency_key": "k-tam-" + field}, self.op_sid)
                self.assertEqual(st, 403, f"tampered outer {field} unexpectedly executed!")
            conn.execute("UPDATE orders SET canonical_json=? WHERE order_id=?", (json.dumps(orig_json), oid))
            conn.commit()

    def test_reg_c04_agent_self_approval_rejected(self):
        svc = ApprovalService()
        order = {"order_id": "ord-agent", "items": []}
        svc.request("apr-ag", "ord-agent", order)
        for bad_actor in ("agent", "agent:orchestrator", "system", "llm-worker", "bot-1"):
            with self.assertRaises(PermissionError):
                svc.approve("apr-ag", bad_actor)

    def test_reg_c05_duplicate_approval_rejected(self):
        o = self._submit_atta()
        st1, _ = self._call(f"/api/v1/orders/{o['order_id']}/approvals", {"action": "approve"}, self.op_sid)
        st2, _ = self._call(f"/api/v1/orders/{o['order_id']}/approvals", {"action": "approve"}, self.op_sid)
        self.assertEqual(st1, 200)
        self.assertEqual(st2, 409)

    def test_reg_c06_rejected_order_execution_blocked(self):
        o = self._submit_atta()
        oid = o["order_id"]
        st_r, res_r = self._call(f"/api/v1/orders/{oid}/approvals", {"action": "reject", "reason": "bad price"}, self.op_sid)
        self.assertEqual(st_r, 200)
        self.assertEqual(res_r["lifecycle"]["state"], "REJECTED")
        st_ex, _ = self._call(f"/api/v1/orders/{oid}/approvals", {"action": "execute", "idempotency_key": "k-rej"}, self.op_sid)
        self.assertEqual(st_ex, 409)
        with self.ctx["db"].connect() as conn:
            self.assertEqual(conn.execute("SELECT COUNT(*) FROM mock_transaction WHERE order_id=?", (oid,)).fetchone()[0], 0)

    def test_reg_c07_completed_order_immutable_no_repeat_execute_or_reject(self):
        o = self._submit_atta()
        oid = o["order_id"]
        self._call(f"/api/v1/orders/{oid}/approvals", {"action": "approve"}, self.op_sid)
        st1, _ = self._call(f"/api/v1/orders/{oid}/approvals", {"action": "execute", "idempotency_key": "k-c7"}, self.op_sid)
        self.assertEqual(st1, 200)
        st2, _ = self._call(f"/api/v1/orders/{oid}/approvals", {"action": "execute", "idempotency_key": "k-c7-2"}, self.op_sid)
        st_rej, _ = self._call(f"/api/v1/orders/{oid}/approvals", {"action": "reject", "reason": "late"}, self.op_sid)
        self.assertEqual(st2, 409)
        self.assertEqual(st_rej, 409)
        self.assertEqual(self.ctx["gateway"].get_order(oid)["lifecycle"]["state"], "COMPLETED")
        self.assertEqual(self.ctx["gateway"].read_approval(o["approval_requirement"]["approval_id"])["status"], "APPROVED")

    def test_reg_c08_bearer_token_never_stored_in_sqlite_f02(self):
        o = self._submit_atta()
        oid = o["order_id"]
        self._call(f"/api/v1/orders/{oid}/approvals", {"action": "approve"}, self.op_sid)
        self._call(f"/api/v1/orders/{oid}/approvals", {"action": "execute", "idempotency_key": "k-f02"}, self.op_sid)
        with self.ctx["db"].connect() as conn:
            dump = "\n".join(str(tuple(r)) for tbl in ("approval_record", "audit_event", "orders") for r in conn.execute(f"SELECT * FROM {tbl}").fetchall())
        self.assertNotIn(self.op_sid, dump)
        self.assertNotIn(self.op_token, dump)
        apr = self.ctx["gateway"].read_approval(o["approval_requirement"]["approval_id"])
        self.assertTrue(apr["approved_by"].startswith("local-operator-"))

    def test_reg_c09_viewer_blocked_and_exact_route_regex(self):
        _, lg_v = self._call("/api/v1/auth/login", {"token": self.view_token})
        v_sid = lg_v["session_id"]
        st_v, _ = self._call("/api/v1/orders", {"filename": "a.txt", "content_b64": base64.b64encode(b"sugar 1 kg").decode(), "channel": "text", "text": "sugar 1 kg"}, v_sid)
        self.assertEqual(st_v, 403)
        st_bad_path, _ = self._call("/api/v1/orders/ord-1/extra/approvals", {"action": "approve"}, self.op_sid)
        self.assertEqual(st_bad_path, 404)


class AgentGovernanceTests(unittest.TestCase):
    def _reg(self, **extra):
        ctx = {"max_tool_calls": 24, "max_execution_steps": 32, "history": [], **extra}
        return ToolRegistry(ctx)

    def test_reg_d01_call_budget_24_allowed(self):
        r = self._reg()
        for _ in range(24):
            self.assertEqual(r.call("identify_input_format", {"format": "text"})["status"], "OK")

    def test_reg_d02_call_budget_25_rejected(self):
        r = self._reg()
        for _ in range(24):
            r.call("identify_input_format", {"format": "text"})
        with self.assertRaises(RuntimeError):
            r.call("identify_input_format", {"format": "text"})

    def test_reg_d03_step_budget_32_allowed(self):
        r = ToolRegistry({"max_tool_calls": 40, "max_execution_steps": 32})
        for _ in range(32):
            self.assertEqual(r.call("identify_input_format", {"format": "text"})["status"], "OK")

    def test_reg_d04_step_budget_33_rejected(self):
        r = ToolRegistry({"max_tool_calls": 40, "max_execution_steps": 32})
        for _ in range(32):
            r.call("identify_input_format", {"format": "text"})
        with self.assertRaises(RuntimeError):
            r.call("identify_input_format", {"format": "text"})

    def test_reg_d05_nested_recursive_calls_enforced_at_24_f10(self):
        r = self._reg()
        executed = [0]
        def rec(args):
            executed[0] += 1
            if args["d"] > 1:
                r.call("rec_tool", {"d": args["d"] - 1})
            return {"status": "OK"}
        r.functions["rec_tool"] = rec
        with self.assertRaises(RuntimeError):
            r.call("rec_tool", {"d": 30})
        self.assertEqual(executed[0], 24)
        self.assertEqual(len(r.calls), 24)

    def test_reg_d06_failed_calls_recorded_and_budgeted(self):
        r = self._reg()
        for _ in range(24):
            with self.assertRaises(KeyError):
                r.call("lookup_inventory", {})
        self.assertEqual(len(r.calls), 24)
        self.assertTrue(all(c["status"] == "ERROR" for c in r.calls))
        with self.assertRaises(RuntimeError):
            r.call("lookup_inventory", {})

    def test_reg_d07_allowlist_bypass_blocked(self):
        r = self._reg()
        with self.assertRaises(PermissionError):
            r.call("arbitrary_shell_tool", {"cmd": "dir"})

    def test_reg_d08_generate_order_receipt_rejects_unguarded_outbox_f03(self):
        tmp = Path(tempfile.mkdtemp())
        db = Database(tmp / "rcp.sqlite3"); db.initialize()
        gw = ToolGateway(db)
        from packages.sie import MultimodalSIEAdapter
        r = ToolRegistry({"gateway": gw, "adapter": MultimodalSIEAdapter(ExecutionMode.OFFLINE_TEST), "max_tool_calls": 24, "max_execution_steps": 32})
        with self.assertRaises(PermissionError):
            r.call("generate_order_receipt", {"envelope": {"message_id": "m1", "order_id": "o1", "language": "en", "text": "FORGED", "guard_id": None}})
        # HOLD order blocked
        gw.save_order({
            "order_id": "ord-hold-r", "customer_id": "C-001", "language": "en", "decision": "HOLD",
            "transaction_status": "HOLD", "digest": "d1", "items": [],
            "lifecycle": {"state": "HOLD", "history": ["RECEIVED", "EVIDENCE_STORED", "FORMAT_IDENTIFIED", "CONTENT_EXTRACTED", "FIELDS_VALIDATED", "CUSTOMER_RESOLVED", "PRODUCTS_MATCHED", "RULES_EVALUATED", "DECISION_MADE", "HOLD"]},
        })
        with self.assertRaises(PermissionError):
            r.call("generate_order_receipt", {"order_id": "ord-hold-r"})
        with db.connect() as conn:
            self.assertEqual(conn.execute("SELECT COUNT(*) FROM outbox").fetchone()[0], 0)

    def test_reg_d09_tool_timeout_and_deterministic_sha256_hash(self):
        r = ToolRegistry({"max_tool_calls": 24, "max_execution_steps": 32, "tool_timeout_s": 0.1})
        r.functions["slow"] = lambda _: time.sleep(0.35) or {"status": "OK"}
        with self.assertRaises(TimeoutError):
            r.call("slow", {"x": 1})
        self.assertEqual(r.calls[0]["status"], "ERROR")
        self.assertEqual(len(r.calls[0]["arguments_hash"]), 16)
        self.assertEqual(r.calls[0]["arguments_hash"], ToolRegistry._arg_digest({"x": 1}))


if __name__ == "__main__":
    unittest.main()
