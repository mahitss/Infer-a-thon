"""Stdlib HTTP API for the operator workspace with local token authentication."""
from __future__ import annotations

import base64
import json
import os
import uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import unquote, urlparse

from apps.b2b_order_desk.auth import AuthError, AuthManager
from apps.b2b_order_desk.context import build_context
from packages.domain.approvals import order_hash
from packages.domain.lifecycle import advance, validate_transition
from packages.integrations import MockOrderAPI

STATIC = Path(__file__).resolve().parent / "static"
PUBLIC_GET = {"/", "/api/v1/healthz", "/api/v1/auth/status"}
PUBLIC_POST = {"/api/v1/auth/login"}


class Handler(BaseHTTPRequestHandler):
    ctx = None
    auth: AuthManager = None
    allowed_origin = "http://127.0.0.1:8765"

    def log_message(self, fmt, *args):
        if os.environ.get("ORDER_DESK_LOG", "0") == "1":
            super().log_message(fmt, *args)

    def _send(self, status: int, payload: dict, extra_headers: dict = None) -> None:
        data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self._security_headers()
        for k, v in (extra_headers or {}).items():
            self.send_header(k, v)
        self.end_headers()
        self.wfile.write(data)

    def _security_headers(self) -> None:
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("X-Frame-Options", "DENY")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("Cache-Control", "no-store")

    def _origin_ok(self) -> bool:
        origin = (self.headers.get("Origin") or "").strip()
        if not origin:
            return True  # non-browser clients use Authorization header
        return origin == self.allowed_origin

    def _session(self, required_role: str = "viewer"):
        if not self._origin_ok():
            raise AuthError("ORIGIN_REJECTED")
        header = self.headers.get("Authorization", "")
        if not header.startswith("Bearer "):
            raise AuthError("AUTH_REQUIRED")
        return self.auth.resolve_session(header[7:].strip(), required_role)

    def _json_body(self) -> dict:
        length = int(self.headers.get("Content-Length", "0"))
        if length > 4 * 1024 * 1024:
            raise ValueError("body too large")
        return json.loads(self.rfile.read(length).decode("utf-8") or "{}")

    def do_GET(self):
        path = urlparse(self.path).path
        if path == "/api/v1/healthz":
            return self._send(200, {"status": "ok", "mode": self.ctx["adapter"].mode})
        if path == "/api/v1/auth/status":
            return self._send(200, {"configured": self.auth.configured()})
        if path == "/" or path.startswith("/static/"):
            return self._static(path)
        try:
            self._session("viewer")
        except AuthError as exc:
            return self._send(401, {"error": str(exc)})
        if path == "/api/v1/orders":
            with self.ctx["db"].connect() as conn:
                rows = conn.execute("SELECT order_id,customer_id,language,decision,transaction_status,canonical_json FROM orders ORDER BY created_at DESC LIMIT 50").fetchall()
            orders = []
            for r in rows:
                item = {k: r[k] for k in ("order_id", "customer_id", "language", "decision", "transaction_status")}
                try:
                    item["processing_status"] = json.loads(r["canonical_json"]).get("processing_status", "-")
                except Exception:
                    item["processing_status"] = "-"
                orders.append(item)
            return self._send(200, {"orders": orders})
        if path.startswith("/api/v1/orders/") and path.endswith("/transaction"):
            order_id = unquote(path.split("/")[4])
            try:
                return self._send(200, self.ctx["gateway"].get_order(order_id))
            except KeyError:
                return self._send(404, {"error": "ORDER_NOT_FOUND"})
        if path.startswith("/api/v1/orders/") and path.endswith("/trace"):
            order_id = unquote(path.split("/")[4])
            with self.ctx["db"].connect() as conn:
                row = conn.execute("SELECT trace_json FROM agent_run WHERE order_id=? ORDER BY created_at DESC LIMIT 1",
                                   (order_id,)).fetchone()
            return self._send(200, {"trace": json.loads(row[0]) if row else []})
        return self._send(404, {"error": "NOT_FOUND"})

    def _static(self, path):
        if path == "/":
            target = STATIC / "index.html"
        else:
            name = Path(unquote(path)).name
            target = STATIC / name
        if not str(target.resolve()).startswith(str(STATIC.resolve())) or not target.is_file():
            return self._send(404, {"error": "NOT_FOUND"})
        data = target.read_bytes()
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8" if target.suffix == ".html" else
                         ("text/css; charset=utf-8" if target.suffix == ".css" else
                          "application/javascript; charset=utf-8"))
        self.send_header("Content-Length", str(len(data)))
        self._security_headers()
        self.end_headers()
        self.wfile.write(data)

    def do_POST(self):
        path = urlparse(self.path).path
        try:
            body = self._json_body()
        except Exception:
            return self._send(400, {"error": "INVALID_JSON"})
        try:
            if path in PUBLIC_POST:
                return self._login(body)
            session = self._session("operator")
            if path == "/api/v1/auth/logout":
                self.auth.logout(session.session_id)
                return self._send(200, {"status": "LOGGED_OUT"})
            if path == "/api/v1/orders":
                return self._create_order(body, session)
            parts = path.split("/")
            if len(parts) >= 6 and parts[5] == "approvals":
                return self._approval(parts[4], body, session)
            return self._send(404, {"error": "NOT_FOUND"})
        except AuthError as exc:
            return self._send(401 if str(exc) != "FORBIDDEN" else 403, {"error": str(exc)})
        except (ValueError, KeyError, PermissionError) as exc:
            return self._send(400, {"error": type(exc).__name__, "message": str(exc)})

    def _login(self, body):
        try:
            session = self.auth.login(body.get("token", ""), self.client_address[0])
        except AuthError as exc:
            status = 429 if str(exc) == "LOGIN_RATE_LIMITED" else 401
            return self._send(status, {"error": str(exc)})
        return self._send(200, {"session_id": session.session_id, "role": session.role,
                                "expires_in": 1800})

    def _create_order(self, body, session):
        content = base64.b64decode(body.get("content_b64", ""), validate=True)
        asset = self.ctx["evidence"].save(filename=body.get("filename", "order.txt"),
                                          content=content, channel=body.get("channel", "text"),
                                          claimed_language=body.get("language", "en"),
                                          metadata={"sender_ref": body.get("sender_ref", "sharma"),
                                                    "transcript": body.get("transcript"),
                                                    "rows": body.get("rows"),
                                                    "language": body.get("language", "en")})
        self.ctx["gateway"].create_evidence(asset.to_dict())
        order_id = "ord-" + uuid.uuid4().hex[:10]
        order = self.ctx["orchestrator"].process(
            order_id=order_id, evidence_ids=[asset.evidence_id],
            claimed_language=body.get("language", "en"),
            sender_ref=body.get("sender_ref", "sharma"),
            allow_partial=bool(body.get("allow_partial", False)),
            manual_items=body.get("manual_items"),
            text_override=body.get("text"))
        return self._send(201, order)

    def _approval(self, order_id, body, session):
        action = body.get("action", "approve")
        order = self.ctx["gateway"].get_order(order_id)
        approval_id = order["approval_requirement"]["approval_id"]
        service = self.ctx["orchestrator"].approvals
        record = service.get(approval_id)
        actor = session.session_id
        if action == "approve":
            record = service.approve(approval_id, actor)
            self.ctx["gateway"].update_approval(record)
            lc = order.get("lifecycle", {})
            if lc.get("state") == "HUMAN_APPROVAL_REQUIRED":
                lc["history"] = advance(lc.get("history", ["RECEIVED"]), "APPROVED")
                lc["state"] = "APPROVED"
                self.ctx["gateway"].save_order(order)
            return self._send(200, {"approval_id": approval_id, "status": record["status"]})
        if action == "execute":
            bound_order = order["approval_requirement"].get("bound_order", order)
            if not service.is_valid(approval_id, bound_order):
                return self._send(403, {"error": "APPROVAL_INVALID"})
            txn = MockOrderAPI().execute(
                order=bound_order, approval=record,
                idempotency_key=body.get("idempotency_key", str(uuid.uuid4())),
                gateway=self.ctx["gateway"],
                guard_decision=order["guard_result"].get("decision"),
                allow_test_decision=(self.ctx["adapter"].mode.value == "OFFLINE_TEST"))
            order["transaction_status"] = "EXECUTED_MOCK"
            order["mock_transaction"] = txn
            lc = order.get("lifecycle", {})
            while lc.get("history") and lc["history"][-1] in ("APPROVED", "GUARDED", "EXECUTED_MOCK"):
                nxt = {"APPROVED": "GUARDED", "GUARDED": "EXECUTED_MOCK",
                       "EXECUTED_MOCK": "COMPLETED"}[lc["history"][-1]]
                lc["history"] = advance(lc["history"], nxt)
            lc["state"] = lc["history"][-1] if lc.get("history") else "COMPLETED"
            self.ctx["gateway"].save_order(order)
            return self._send(200, order)
        if action == "reject":
            record = service.reject(approval_id, actor, body.get("reason", "rejected"))
            self.ctx["gateway"].update_approval(record)
            return self._send(200, {"status": record["status"]})
        return self._send(400, {"error": "UNKNOWN_APPROVAL_ACTION"})


def run(host: str = "127.0.0.1", port: int = 8765) -> None:
    ctx = build_context()
    ctx["auth"] = AuthManager()
    Handler.ctx = ctx
    Handler.auth = ctx["auth"]
    Handler.allowed_origin = os.environ.get("ORDER_DESK_ALLOWED_ORIGIN", f"http://{host}:{port}")
    server = ThreadingHTTPServer((host, port), Handler)
    print(f"B2B Order Desk listening on http://{host}:{port}")
    server.serve_forever()


if __name__ == "__main__":
    run()
