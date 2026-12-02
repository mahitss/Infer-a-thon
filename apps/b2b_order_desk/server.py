"""Stdlib HTTP API for the operator workspace."""
from __future__ import annotations

import base64
import json
import os
import uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import unquote, urlparse

from apps.b2b_order_desk.context import build_context
from packages.domain.approvals import order_hash
from packages.integrations import MockOrderAPI

STATIC = Path(__file__).resolve().parent / "static"


class Handler(BaseHTTPRequestHandler):
    ctx = None

    def log_message(self, fmt, *args):
        if os.environ.get("ORDER_DESK_LOG", "0") == "1":
            super().log_message(fmt, *args)

    def _send(self, status: int, payload: dict) -> None:
        data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def _json_body(self) -> dict:
        length = int(self.headers.get("Content-Length", "0"))
        if length > 4 * 1024 * 1024:
            raise ValueError("body too large")
        return json.loads(self.rfile.read(length).decode("utf-8") or "{}")

    def do_GET(self):
        path = urlparse(self.path).path
        if path == "/api/v1/healthz":
            return self._send(200, {"status": "ok", "mode": self.ctx["adapter"].mode})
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
        if path == "/" or path.startswith("/static/"):
            return self._static(path)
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
        self.end_headers()
        self.wfile.write(data)

    def do_POST(self):
        path = urlparse(self.path).path
        try:
            body = self._json_body()
        except Exception:
            return self._send(400, {"error": "INVALID_JSON"})
        try:
            if path == "/api/v1/orders":
                return self._create_order(body)
            parts = path.split("/")
            if len(parts) >= 6 and parts[5] == "approvals":
                return self._approval(parts[4], body)
            return self._send(404, {"error": "NOT_FOUND"})
        except (ValueError, KeyError, PermissionError) as exc:
            return self._send(400, {"error": type(exc).__name__, "message": str(exc)})

    def _create_order(self, body):
        content = base64.b64decode(body.get("content_b64", ""), validate=True)
        asset = self.ctx["evidence"].save(filename=body.get("filename", "order.txt"),
                                          content=content, channel=body.get("channel", "text"),
                                          claimed_language=body.get("language", "en"),
                                          metadata={"sender_ref": body.get("sender_ref", "sharma")})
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

    def _approval(self, order_id, body):
        action = body.get("action", "approve")
        order = self.ctx["gateway"].get_order(order_id)
        approval_id = order["approval_requirement"]["approval_id"]
        service = self.ctx["orchestrator"].approvals
        record = service.get(approval_id)
        if action == "approve":
            record = service.approve(approval_id, body.get("actor", "operator"))
            self.ctx["gateway"].update_approval(record)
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
            self.ctx["gateway"].save_order(order)
            return self._send(200, order)
        if action == "reject":
            record = service.reject(approval_id, body.get("actor", "operator"),
                                    body.get("reason", "rejected"))
            self.ctx["gateway"].update_approval(record)
            return self._send(200, {"status": record["status"]})
        return self._send(400, {"error": "UNKNOWN_APPROVAL_ACTION"})


def run(host: str = "127.0.0.1", port: int = 8765) -> None:
    Handler.ctx = build_context()
    server = ThreadingHTTPServer((host, port), Handler)
    print(f"B2B Order Desk listening on http://{host}:{port}")
    server.serve_forever()


if __name__ == "__main__":
    run()
