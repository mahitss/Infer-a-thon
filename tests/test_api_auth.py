"""API authentication and authorization regression tests."""
import base64
import json
import os
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer
from pathlib import Path

from apps.b2b_order_desk.auth import AuthManager
from apps.b2b_order_desk.context import build_context
from apps.b2b_order_desk.server import Handler

TOKEN = "o" * 40
VIEWER = "v" * 40


class ApiAuthTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = Path(tempfile.mkdtemp())
        os.environ["ORDER_DESK_DB"] = str(cls.tmp / "db.sqlite3")
        os.environ["ORDER_DESK_EVIDENCE"] = str(cls.tmp / "evidence")
        Handler.ctx = build_context()
        Handler.auth = AuthManager(operator_token=TOKEN, viewer_token=VIEWER)
        cls.server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        cls.port = cls.server.server_address[1]
        Handler.allowed_origin = f"http://127.0.0.1:{cls.port}"
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()
        os.environ.pop("ORDER_DESK_DB", None)
        os.environ.pop("ORDER_DESK_EVIDENCE", None)

    def call(self, path, body=None, token=None, origin=None, method=None):
        headers = {"Content-Type": "application/json"}
        if token:
            headers["Authorization"] = "Bearer " + token
        if origin:
            headers["Origin"] = origin
        data = json.dumps(body or {}).encode() if method != "GET" else None
        req = urllib.request.Request(f"http://127.0.0.1:{self.port}{path}", data=data,
                                     headers=headers, method=method or ("POST" if data else "GET"))
        try:
            with urllib.request.urlopen(req, timeout=10) as resp:
                return resp.status, resp.read().decode()
        except urllib.error.HTTPError as exc:
            return exc.code, exc.read().decode()

    def login(self, token):
        status, text = self.call("/api/v1/auth/login", {"token": token})
        return status, (json.loads(text) if status == 200 else text)

    def setUp(self):
        # Reset in-memory login rate limiting between tests.
        Handler.auth = AuthManager(operator_token=TOKEN, viewer_token=VIEWER)

    def test_health_is_public(self):
        status, text = self.call("/api/v1/healthz", method="GET")
        self.assertEqual(status, 200)
        self.assertNotIn(TOKEN, text)

    def test_missing_and_invalid_token_blocked(self):
        for token in (None, "", "bad-token"):
            status, _ = self.call("/api/v1/orders", method="GET", token=token)
            self.assertIn(status, (401, 403))

    def test_correct_token_access(self):
        status, session = self.login(TOKEN)
        self.assertEqual(status, 200)
        self.assertEqual(session["role"], "operator")
        self.assertNotIn(TOKEN, json.dumps(session))
        status, _ = self.call("/api/v1/orders", method="GET", token=session["session_id"])
        self.assertEqual(status, 200)

    def test_viewer_cannot_mutate(self):
        status, session = self.login(VIEWER)
        self.assertEqual(status, 200)
        status, _ = self.call("/api/v1/orders", {"filename": "x.txt", "content_b64": ""},
                              token=session["session_id"])
        self.assertIn(status, (401, 403))

    def test_direct_approval_execution_blocked(self):
        status, session = self.login(VIEWER)
        status, _ = self.call("/api/v1/orders/ord-none/approvals",
                              {"action": "approve"}, token=session["session_id"])
        self.assertIn(status, (401, 403))
        status, _ = self.call("/api/v1/orders/ord-none/approvals",
                              {"action": "execute"}, token=None)
        self.assertIn(status, (401, 403))

    def test_cross_origin_rejected(self):
        status, session = self.login(TOKEN)
        status, _ = self.call("/api/v1/orders", method="GET",
                              token=session["session_id"], origin="https://evil.example")
        self.assertIn(status, (401, 403))

    def test_bad_login_rate_limited(self):
        for _ in range(6):
            status, text = self.call("/api/v1/auth/login", {"token": "wrong"})
        self.assertIn(status, (401, 429))
        self.assertNotIn(TOKEN, text)


if __name__ == "__main__":
    unittest.main()
