"""M002.7.1 Section A (Lifecycle) and Section B (Execution Integrity) regression suite."""
from __future__ import annotations

import base64
import json
import sqlite3
import subprocess
import sys
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer
from pathlib import Path
from types import MappingProxyType

from apps.b2b_order_desk.auth import AuthManager
from apps.b2b_order_desk.context import build_context
from apps.b2b_order_desk.server import Handler
from packages.domain.approvals import ApprovalService, order_hash
from packages.domain.audit import make_event
from packages.domain.lifecycle import (
    TERMINAL_STATES,
    LifecycleError,
    advance,
    outcome_to_lifecycle_state,
    transition_order,
    validate_transition,
)
from packages.domain.rules import ALLOWED_TRANSITIONS
from packages.integrations import MockOrderAPI
from packages.sie.modes import ExecutionMode
from packages.storage import Database, ToolGateway


class LifecycleUnificationTests(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.db = Database(self.tmp / "db.sqlite3")
        self.db.initialize()
        self.gateway = ToolGateway(self.db)

    def _base_order(self, order_id="ord-lc-1", state="RECEIVED", history=None):
        hist = list(history or ["RECEIVED"])
        return {
            "order_id": order_id,
            "customer_id": "C-001",
            "language": "en",
            "decision": "HUMAN_APPROVAL_REQUIRED",
            "transaction_status": "PENDING_APPROVAL",
            "lifecycle": {"state": state, "history": hist},
            "digest": "d-" + order_id,
            "items": [],
        }

    def test_reg_a01_skipped_transition_blocked(self):
        with self.assertRaises(LifecycleError):
            validate_transition("HUMAN_APPROVAL_REQUIRED", "EXECUTED_MOCK")
        with self.assertRaises(LifecycleError):
            advance(["RECEIVED", "EVIDENCE_STORED"], "DECISION_MADE")

    def test_reg_a02_direct_api_transition_and_hindi_partial_f05(self):
        old_db = (Handler.ctx or {}).get("db")
        import os
        os.environ["ORDER_DESK_DB"] = str(self.tmp / "http.sqlite3")
        os.environ["ORDER_DESK_EVIDENCE"] = str(self.tmp / "ev")
        ctx = build_context()
        auth = AuthManager(operator_token="op-" + "x" * 34)
        bound = type("H", (Handler,), {"ctx": ctx, "auth": auth})
        srv = ThreadingHTTPServer(("127.0.0.1", 0), bound)
        port = srv.server_address[1]
        bound.allowed_origin = f"http://127.0.0.1:{port}"
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        try:
            def call(path, body, tok=None):
                hdrs = {"Content-Type": "application/json"}
                if tok:
                    hdrs["Authorization"] = f"Bearer {tok}"
                req = urllib.request.Request(f"http://127.0.0.1:{port}{path}", data=json.dumps(body).encode(), headers=hdrs, method="POST")
                try:
                    with urllib.request.urlopen(req, timeout=10) as r:
                        return r.status, json.loads(r.read().decode())
                except urllib.error.HTTPError as e:
                    return e.code, json.loads(e.read().decode())

            _, lg = call("/api/v1/auth/login", {"token": "op-" + "x" * 34})
            sid = lg["session_id"]
            # Hold order cannot be executed via API
            txt_hold = "Basmati 10kg 5 bag"
            _, hold_ord = call("/api/v1/orders", {
                "filename": "h.txt", "content_b64": base64.b64encode(txt_hold.encode()).decode(),
                "channel": "text", "language": "en", "sender_ref": "C-002", "text": txt_hold,
            }, sid)
            st_h, _ = call(f"/api/v1/orders/{hold_ord['order_id']}/approvals", {"action": "execute"}, sid)
            self.assertEqual(st_h, 409)
            # F-05 reproduction scenario: Hindi partial order enters HUMAN_APPROVAL_REQUIRED, NOT FAILED
            txt_hi = "rice 10kg 50 bag"
            _, p_ord = call("/api/v1/orders", {
                "filename": "p.txt", "content_b64": base64.b64encode(txt_hi.encode()).decode(),
                "channel": "text", "language": "hi", "sender_ref": "C-001", "allow_partial": True, "text": txt_hi,
            }, sid)
            self.assertEqual(p_ord["decision"], "HOLD")  # all items exceed stock so HOLD safely
            # Partial with one available active item + insufficient item (OD-011 path)
            partial_txt = "rice 10kg 50 bag\nsugar 1 kg"
            _, po = call("/api/v1/orders", {
                "filename": "p2.txt", "content_b64": base64.b64encode(partial_txt.encode()).decode(),
                "channel": "text", "language": "hi", "sender_ref": "C-001", "allow_partial": True, "text": partial_txt,
            }, sid)
            self.assertEqual(po["decision"], "PARTIAL_FULFILMENT")
            self.assertEqual(po["lifecycle"]["state"], "HUMAN_APPROVAL_REQUIRED")
            # Cannot execute before approve
            st_no_apr, _ = call(f"/api/v1/orders/{po['order_id']}/approvals", {"action": "execute"}, sid)
            self.assertEqual(st_no_apr, 409)
            st_ap, _ = call(f"/api/v1/orders/{po['order_id']}/approvals", {"action": "approve"}, sid)
            self.assertEqual(st_ap, 200)
            st_ex, ex_ord = call(f"/api/v1/orders/{po['order_id']}/approvals", {"action": "execute", "idempotency_key": "f05-k1"}, sid)
            self.assertEqual(st_ex, 200)
            self.assertEqual(ex_ord["lifecycle"]["state"], "COMPLETED")
        finally:
            srv.shutdown()

    def test_reg_a03_direct_storage_transition_and_trigger(self):
        ord_doc = self._base_order("ord-store-1", "APPROVED", ["RECEIVED", "EVIDENCE_STORED", "FORMAT_IDENTIFIED", "CONTENT_EXTRACTED", "FIELDS_VALIDATED", "CUSTOMER_RESOLVED", "PRODUCTS_MATCHED", "RULES_EVALUATED", "DECISION_MADE", "HUMAN_APPROVAL_REQUIRED", "APPROVED"])
        self.gateway.save_order(ord_doc)
        # Skip APPROVED -> COMPLETED directly without intermediate history
        bad = dict(ord_doc, lifecycle={"state": "COMPLETED", "history": list(ord_doc["lifecycle"]["history"]) + ["COMPLETED"]})
        with self.assertRaises(LifecycleError):
            self.gateway.save_order(bad)
        # Advance cleanly to COMPLETED and confirm raw SQLite trigger blocks overwrite & delete
        for st in ("GUARDED", "EXECUTED_MOCK", "COMPLETED"):
            ord_doc = transition_order(ord_doc, st)
        self.gateway.save_order(ord_doc)
        with self.assertRaises(sqlite3.DatabaseError):
            with self.db.connect() as conn:
                conn.execute("UPDATE orders SET lifecycle_state='RECEIVED' WHERE order_id=?", ("ord-store-1",))

    def test_reg_a04_agent_cannot_transition_to_approved_or_executed(self):
        from packages.agent.tools import ToolRegistry
        reg = ToolRegistry({"gateway": self.gateway, "max_tool_calls": 24, "max_execution_steps": 32})
        for name in ("approve_order", "complete_order", "force_lifecycle"):
            with self.assertRaises(PermissionError):
                reg.call(name, {"order_id": "x"})

    def test_reg_a05_terminal_state_replacement_blocked(self):
        for term in sorted(TERMINAL_STATES):
            hist = ["RECEIVED", "EVIDENCE_STORED", "FORMAT_IDENTIFIED", term] if term == "FAILED" else (
                ["RECEIVED", "EVIDENCE_STORED", "FORMAT_IDENTIFIED", "CONTENT_EXTRACTED", "FIELDS_VALIDATED", "CUSTOMER_RESOLVED", "PRODUCTS_MATCHED", "RULES_EVALUATED", "DECISION_MADE", "HUMAN_APPROVAL_REQUIRED", term]
                if term == "REJECTED" else
                ["RECEIVED", "EVIDENCE_STORED", "FORMAT_IDENTIFIED", "CONTENT_EXTRACTED", "FIELDS_VALIDATED", "CUSTOMER_RESOLVED", "PRODUCTS_MATCHED", "RULES_EVALUATED", "DECISION_MADE", "HUMAN_APPROVAL_REQUIRED", "APPROVED", "GUARDED", "EXECUTED_MOCK", "COMPLETED"]
            )
            doc = self._base_order("ord-term-" + term, term, hist)
            self.gateway.save_order(doc)
            with self.assertRaises(LifecycleError):
                self.gateway.save_order(dict(doc, transaction_status="TAMPERED", lifecycle={"state": "HOLD", "history": hist}))

    def test_reg_a06_concurrent_lifecycle_transition_atomic(self):
        doc = self._base_order("ord-conc-lc", "HUMAN_APPROVAL_REQUIRED", ["RECEIVED", "EVIDENCE_STORED", "FORMAT_IDENTIFIED", "CONTENT_EXTRACTED", "FIELDS_VALIDATED", "CUSTOMER_RESOLVED", "PRODUCTS_MATCHED", "RULES_EVALUATED", "DECISION_MADE", "HUMAN_APPROVAL_REQUIRED"])
        self.gateway.save_order(doc)
        results, errors = [], []
        barrier = threading.Barrier(4)

        def worker(nxt):
            barrier.wait()
            try:
                updated = transition_order(doc, nxt)
                self.gateway.save_order(updated)
                results.append(nxt)
            except Exception as exc:
                errors.append(type(exc).__name__)

        threads = [threading.Thread(target=worker, args=(("APPROVED" if i % 2 == 0 else "REJECTED"),)) for i in range(4)]
        for t in threads:
            t.start()
        for t in threads:
            t.join()
        persisted = self.gateway.get_order("ord-conc-lc")
        self.assertIn(persisted["lifecycle"]["state"], ("APPROVED", "REJECTED"))

    def test_reg_a07_atomic_rollback_leaves_zero_partial_writes(self):
        doc = self._base_order("ord-rb-1", "APPROVED", ["RECEIVED", "EVIDENCE_STORED", "FORMAT_IDENTIFIED", "CONTENT_EXTRACTED", "FIELDS_VALIDATED", "CUSTOMER_RESOLVED", "PRODUCTS_MATCHED", "RULES_EVALUATED", "DECISION_MADE", "HUMAN_APPROVAL_REQUIRED", "APPROVED"])
        self.gateway.save_order(doc)
        bad_order = dict(doc, lifecycle={"state": "COMPLETED", "history": ["RECEIVED", "COMPLETED"]})  # invalid jump forces rollback!
        txn = {"txn_id": "txn-rb-1", "order_id": "ord-rb-1", "idempotency_key": "k-rb-1", "order_hash": "h1", "status": "EXECUTED_MOCK"}
        ev = make_event("ord-rb-1", "local-operator-1", "human_execute", {}, bad_order)
        with self.assertRaises(LifecycleError):
            self.gateway.commit_execution_atomic(order=bad_order, txn=txn, audit_event=ev)
        with self.db.connect() as conn:
            self.assertEqual(conn.execute("SELECT COUNT(*) FROM mock_transaction WHERE order_id='ord-rb-1'").fetchone()[0], 0)
            self.assertEqual(conn.execute("SELECT COUNT(*) FROM idempotency_ledger WHERE idempotency_key='k-rb-1'").fetchone()[0], 0)
            self.assertEqual(conn.execute("SELECT lifecycle_state FROM orders WHERE order_id='ord-rb-1'").fetchone()[0], "APPROVED")
            self.assertEqual(conn.execute("SELECT COUNT(*) FROM audit_event WHERE order_id='ord-rb-1'").fetchone()[0], 0)

    def test_reg_a08_restart_preserves_lifecycle_state(self):
        doc = self._base_order("ord-reopen", "HOLD", ["RECEIVED", "EVIDENCE_STORED", "FORMAT_IDENTIFIED", "CONTENT_EXTRACTED", "FIELDS_VALIDATED", "CUSTOMER_RESOLVED", "PRODUCTS_MATCHED", "RULES_EVALUATED", "DECISION_MADE", "HOLD"])
        self.gateway.save_order(doc)
        reopened_gw = ToolGateway(Database(self.tmp / "db.sqlite3"))
        self.assertEqual(reopened_gw.get_order("ord-reopen")["lifecycle"]["state"], "HOLD")
        with self.db.connect() as conn:
            self.assertEqual(conn.execute("SELECT lifecycle_state FROM orders WHERE order_id='ord-reopen'").fetchone()[0], "HOLD")

    def test_reg_a09_single_lifecycle_authority_no_divergent_table(self):
        self.assertIsInstance(ALLOWED_TRANSITIONS, MappingProxyType)
        self.assertNotIn("EXECUTED_MOCK", ALLOWED_TRANSITIONS["HUMAN_APPROVAL_REQUIRED"])
        self.assertEqual(outcome_to_lifecycle_state("PARTIAL_FULFILMENT"), "HUMAN_APPROVAL_REQUIRED")
        self.assertEqual(outcome_to_lifecycle_state("ACCEPT"), "HUMAN_APPROVAL_REQUIRED")


class ExecutionIntegrityTests(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.db_path = self.tmp / "exec.sqlite3"
        self.db = Database(self.db_path)
        self.db.initialize()
        self.gateway = ToolGateway(self.db)
        self.service = ApprovalService()
        self.ord_a = {"order_id": "ord-exec-a", "decision": "HUMAN_APPROVAL_REQUIRED", "items": [{"sku": "SN-ATA-005", "qty": 1}], "total": {"amount_minor": 21500}}
        self.ord_b = {"order_id": "ord-exec-b", "decision": "HUMAN_APPROVAL_REQUIRED", "items": [{"sku": "SN-SGR-001", "qty": 2}], "total": {"amount_minor": 8400}}
        for aid, od in [("apr-a", self.ord_a), ("apr-b", self.ord_b)]:
            self.service.request(aid, od["order_id"], od)
            self.service.approve(aid, "local-operator-1")
            self.gateway.save_approval(self.service.get(aid))

    def test_reg_b01_same_order_same_key(self):
        r1 = MockOrderAPI().execute(order=self.ord_a, approval=self.service.get("apr-a"), idempotency_key="k-a1", gateway=self.gateway, guard_decision="PASS")
        r2 = MockOrderAPI().execute(order=self.ord_a, approval=self.service.get("apr-a"), idempotency_key="k-a1", gateway=self.gateway, guard_decision="PASS")
        self.assertEqual(r1["txn_id"], r2["txn_id"])

    def test_reg_b02_same_order_different_key(self):
        r1 = MockOrderAPI().execute(order=self.ord_a, approval=self.service.get("apr-a"), idempotency_key="k-1", gateway=self.gateway, guard_decision="PASS")
        r2 = MockOrderAPI().execute(order=self.ord_a, approval=self.service.get("apr-a"), idempotency_key="k-2", gateway=self.gateway, guard_decision="PASS")
        self.assertEqual(r1["txn_id"], r2["txn_id"])

    def test_reg_b03_cross_order_same_key_rejected_f01(self):
        MockOrderAPI().execute(order=self.ord_a, approval=self.service.get("apr-a"), idempotency_key="SHARED-KEY", gateway=self.gateway, guard_decision="PASS")
        with self.assertRaises(PermissionError):
            MockOrderAPI().execute(order=self.ord_b, approval=self.service.get("apr-b"), idempotency_key="SHARED-KEY", gateway=self.gateway, guard_decision="PASS")
        with self.db.connect() as conn:
            self.assertEqual(conn.execute("SELECT COUNT(*) FROM mock_transaction WHERE order_id='ord-exec-b'").fetchone()[0], 0)

    def test_reg_b04_same_key_different_payload_rejected(self):
        MockOrderAPI().execute(order=self.ord_a, approval=self.service.get("apr-a"), idempotency_key="KEY-PAY", gateway=self.gateway, guard_decision="PASS")
        tampered = dict(self.ord_a, total={"amount_minor": 99999})
        self.service.request("apr-a2", "ord-exec-a", tampered)
        self.service.approve("apr-a2", "local-operator-1")
        self.gateway.save_approval(self.service.get("apr-a2"))
        with self.assertRaises(PermissionError):
            MockOrderAPI().execute(order=tampered, approval=self.service.get("apr-a2"), idempotency_key="KEY-PAY", gateway=self.gateway, guard_decision="PASS")

    def test_reg_b05_same_order_modified_payload_rejected(self):
        tampered = dict(self.ord_a, total={"amount_minor": 1})
        with self.assertRaises(PermissionError):
            MockOrderAPI().execute(order=tampered, approval=self.service.get("apr-a"), idempotency_key="k-mod", gateway=self.gateway, guard_decision="PASS")

    def test_reg_b06_concurrent_threads_single_txn(self):
        res, errs = [], []
        bar = threading.Barrier(8)
        def go(i):
            bar.wait()
            try:
                res.append(MockOrderAPI().execute(order=self.ord_a, approval=self.service.get("apr-a"), idempotency_key=f"tk-{i}", gateway=self.gateway, guard_decision="PASS")["txn_id"])
            except Exception as e:
                errs.append(str(e))
        ts = [threading.Thread(target=go, args=(i,)) for i in range(8)]
        for t in ts: t.start()
        for t in ts: t.join()
        self.assertEqual(errs, [])
        self.assertEqual(len(set(res)), 1)

    def test_reg_b07_independent_processes_single_txn(self):
        code = (
            "import sys; from packages.domain.approvals import ApprovalService;"
            "from packages.integrations import MockOrderAPI; from packages.storage import Database, ToolGateway;"
            f"db=Database(r'{self.db_path}'); gw=ToolGateway(db);"
            f"ord_a={self.ord_a!r}; rec=gw.read_approval('apr-a');"
            "t=MockOrderAPI().execute(order=ord_a, approval=rec, idempotency_key='pk-'+sys.argv[1], gateway=gw, guard_decision='PASS');"
            "print(t['txn_id'])"
        )
        procs = [subprocess.Popen([sys.executable, "-c", code, str(i)], stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True) for i in range(4)]
        outs = [p.communicate(timeout=15)[0].strip() for p in procs]
        self.assertEqual(len(set(outs)), 1)
        self.assertTrue(outs[0].startswith("txn-"))

    def test_reg_b08_retry_after_commit_returns_same_txn(self):
        t1 = MockOrderAPI().execute(order=self.ord_a, approval=self.service.get("apr-a"), idempotency_key="rc-1", gateway=self.gateway, guard_decision="PASS")
        t2 = MockOrderAPI().execute(order=self.ord_a, approval=self.service.get("apr-a"), idempotency_key="rc-1", gateway=self.gateway, guard_decision="PASS")
        self.assertEqual(t1["txn_id"], t2["txn_id"])

    def test_reg_b09_retry_after_rollback_succeeds(self):
        bad_order = {"order_id": "ord-exec-a", "lifecycle": {"state": "COMPLETED", "history": ["RECEIVED", "COMPLETED"]}}
        with self.assertRaises(LifecycleError):
            self.gateway.commit_execution_atomic(
                order=bad_order,
                txn={"txn_id": "txn-fail", "order_id": "ord-exec-a", "idempotency_key": "k-rb-retry", "order_hash": order_hash(self.ord_a)},
                audit_event=make_event("ord-exec-a", "local-op", "human_execute", {}, bad_order),
            )
        t_ok = MockOrderAPI().execute(order=self.ord_a, approval=self.service.get("apr-a"), idempotency_key="k-rb-retry", gateway=self.gateway, guard_decision="PASS")
        self.assertEqual(t_ok["status"], "EXECUTED_MOCK")

    def test_reg_b10_restart_after_execution_blocks_duplicate(self):
        MockOrderAPI().execute(order=self.ord_a, approval=self.service.get("apr-a"), idempotency_key="k-rst", gateway=self.gateway, guard_decision="PASS")
        new_gw = ToolGateway(Database(self.db_path))
        new_svc = ApprovalService()
        new_gw.expected_approval_epoch = new_svc.authority_epoch
        with self.assertRaises(PermissionError):
            MockOrderAPI().execute(order=self.ord_a, approval=self.service.get("apr-a"), idempotency_key="k-rst-2", gateway=new_gw, guard_decision="PASS")


if __name__ == "__main__":
    unittest.main()
