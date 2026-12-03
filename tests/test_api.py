"""HTTP API integration test using a real in-process server."""
import base64
import json
import os
import tempfile
import threading
import unittest
import urllib.request
from http.server import ThreadingHTTPServer
from pathlib import Path

from apps.b2b_order_desk.auth import AuthManager
from apps.b2b_order_desk.context import build_context
from apps.b2b_order_desk.server import Handler


class ApiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = Path(tempfile.mkdtemp())
        os.environ["ORDER_DESK_DB"] = str(cls.tmp / "db.sqlite3")
        os.environ["ORDER_DESK_EVIDENCE"] = str(cls.tmp / "evidence")
        Handler.ctx = build_context()
        Handler.auth = AuthManager(operator_token="t" * 40)
        cls.server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        cls.port = cls.server.server_address[1]
        Handler.allowed_origin = f"http://127.0.0.1:{cls.port}"
        cls.session_id = Handler.auth.login("t" * 40, "test-client").session_id
        cls.headers = {"Content-Type": "application/json",
                       "Authorization": "Bearer " + cls.session_id}
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()
        os.environ.pop("ORDER_DESK_DB", None)
        os.environ.pop("ORDER_DESK_EVIDENCE", None)

    def post(self, path, payload):
        data = json.dumps(payload).encode()
        req = urllib.request.Request(f"http://127.0.0.1:{self.port}{path}", data=data,
                                     headers=self.headers, method="POST")
        with urllib.request.urlopen(req, timeout=10) as resp:
            return resp.status, json.loads(resp.read().decode())

    def get(self, path):
        req = urllib.request.Request(f"http://127.0.0.1:{self.port}{path}", headers=self.headers)
        with urllib.request.urlopen(req, timeout=10) as resp:
            return resp.status, json.loads(resp.read().decode())

    def test_health_and_order_flow(self):
        status, health = self.get("/api/v1/healthz")
        self.assertEqual(status, 200)
        text = "Maggi 12 wala box 2 carton at 144.00"
        payload = {"filename": "order.txt", "content_b64": base64.b64encode(text.encode()).decode(),
                   "channel": "text", "language": "hi", "sender_ref": "C-001", "text": text}
        status, order = self.post("/api/v1/orders", payload)
        self.assertEqual(status, 201)
        self.assertEqual(order["decision"], "HUMAN_APPROVAL_REQUIRED")
        self.assertEqual(order["guard_result"]["decision"], "TEST_ONLY_PASS")
        self.assertTrue(order["approval_requirement"]["approval_id"])
        status, txn = self.get("/api/v1/orders/" + order["order_id"] + "/transaction")
        self.assertEqual(status, 200)
        self.assertEqual(txn["order_id"], order["order_id"])
        status, queue = self.get("/api/v1/orders")
        self.assertGreaterEqual(len(queue["orders"]), 1)

    def test_approval_and_mock_execution(self):
        text = "Atta 5kg 2 bag"
        payload = {"filename": "order.txt", "content_b64": base64.b64encode(text.encode()).decode(),
                   "channel": "text", "language": "en", "sender_ref": "C-001", "text": text}
        _, order = self.post("/api/v1/orders", payload)
        oid = order["order_id"]
        status, approved = self.post(f"/api/v1/orders/{oid}/approvals", {"action": "approve", "actor": "operator"})
        self.assertEqual(status, 200)
        self.assertEqual(approved["status"], "APPROVED")
        status, executed = self.post(f"/api/v1/orders/{oid}/approvals",
                                     {"action": "execute", "actor": "operator", "idempotency_key": oid})
        self.assertEqual(status, 200)
        self.assertEqual(executed["transaction_status"], "EXECUTED_MOCK")
        self.assertEqual(executed["mock_transaction"]["mode"], "MOCK")


if __name__ == "__main__":
    unittest.main()
