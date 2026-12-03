"""Stdlib HTTP API for the operator workspace with local token authentication."""
from __future__ import annotations

import base64
import binascii
import json
import os
import re
import uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import unquote, urlparse

from apps.b2b_order_desk.auth import AuthError, AuthManager
from apps.b2b_order_desk.context import build_context
from packages.domain.approvals import order_hash, validate_approval_record, verify_bound_order_integrity
from packages.domain.audit import make_event
from packages.domain.catalogue import normalize
from packages.domain.lifecycle import LifecycleError, is_terminal, transition_order, validate_transition
from packages.domain.orders import canonical_digest
from packages.ingestion.formats import detect_format
from packages.integrations import MockMessaging, MockOrderAPI
from packages.messaging import GuardedMessage, OutboundPayload, guarded_send
from packages.messaging.guard_receipt import GuardReceipt, GuardReceiptError

STATIC = Path(__file__).resolve().parent / "static"
PUBLIC_GET = {"/", "/api/v1/healthz", "/api/v1/auth/status"}
PUBLIC_POST = {"/api/v1/auth/login"}
DISALLOWED_UPLOAD_EXTS = {".html", ".htm", ".exe", ".bat", ".cmd", ".ps1", ".sh", ".js", ".mjs", ".svg", ".dll"}
ALLOWED_CHANNELS = {"text", "audio", "image", "pdf"}
MAX_B64_CHARS = 24 * 1024 * 1024
APPROVAL_ROUTE_RE = re.compile(r"^/api/v1/orders/([^/]+)/approvals$")
TXN_ROUTE_RE = re.compile(r"^/api/v1/orders/([^/]+)/transaction$")
TRACE_ROUTE_RE = re.compile(r"^/api/v1/orders/([^/]+)/trace$")

DEMO_SCENARIOS = [
    {"id": "messy-reference", "title": "Messy catalogue reference",
     "text": "Maggi 12 wala box 2 carton", "language": "hi", "channel": "text",
     "expectation": "Matched to catalogue code SN-ACK-012 with evidence."},
    {"id": "ambiguous", "title": "Ambiguous order",
     "text": "send 2 cartons of the usual atta", "language": "en", "channel": "audio",
     "expectation": "Asks a question instead of guessing; no transaction."},
    {"id": "rule-hold", "title": "Inventory or credit hold",
     "text": "basmati 10kg 5 bag", "language": "en", "channel": "image",
     "expectation": "Deterministic HOLD with a displayed reason."},
    {"id": "approval", "title": "Human approval",
     "text": "Atta 5kg 2 bag", "language": "en", "channel": "pdf",
     "expectation": "Waits for approval, then creates a mock order."},
    {"id": "multilingual", "title": "Multilingual response",
     "text": "2 carton maggi box kal tak bhej do", "language": "hinglish", "channel": "audio",
     "expectation": "Same-language reply with source evidence."},
]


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
        self.send_header(
            "Content-Security-Policy",
            "default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data:; "
            "object-src 'none'; base-uri 'self'; form-action 'self'; frame-ancestors 'none'",
        )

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
        if path == "/api/v1/dashboard":
            return self._send(200, self._dashboard())
        if path == "/api/v1/demo/scenarios":
            return self._send(200, {"scenarios": DEMO_SCENARIOS})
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
        m_txn = TXN_ROUTE_RE.match(path)
        if m_txn:
            order_id = unquote(m_txn.group(1))
            try:
                return self._send(200, self.ctx["gateway"].get_order(order_id))
            except KeyError:
                return self._send(404, {"error": "ORDER_NOT_FOUND"})
        m_trace = TRACE_ROUTE_RE.match(path)
        if m_trace:
            order_id = unquote(m_trace.group(1))
            with self.ctx["db"].connect() as conn:
                row = conn.execute("SELECT trace_json FROM agent_run WHERE order_id=? ORDER BY created_at DESC LIMIT 1",
                                   (order_id,)).fetchone()
            return self._send(200, {"trace": json.loads(row[0]) if row else []})
        return self._send(404, {"error": "NOT_FOUND"})

    def _dashboard(self):
        counters = {"total": 0, "awaiting_clarification": 0, "awaiting_approval": 0,
                    "held": 0, "completed_mock": 0, "failed": 0}
        with self.ctx["db"].connect() as conn:
            rows = conn.execute("SELECT canonical_json FROM orders").fetchall()
        for row in rows:
            try:
                order = json.loads(row[0])
            except Exception:
                counters["failed"] += 1
                continue
            counters["total"] += 1
            state = order.get("lifecycle", {}).get("state", "")
            if state == "CLARIFICATION_REQUIRED":
                counters["awaiting_clarification"] += 1
            if state in ("HUMAN_APPROVAL_REQUIRED", "APPROVED") or \
                    order.get("transaction_status") == "PENDING_APPROVAL":
                counters["awaiting_approval"] += 1
            if state == "HOLD" or order.get("decision") == "HOLD":
                counters["held"] += 1
            if order.get("transaction_status") == "EXECUTED_MOCK":
                counters["completed_mock"] += 1
            if state == "FAILED" or order.get("processing_status") == "FAILED":
                counters["failed"] += 1
        return {"counters": counters, "mode": self.ctx["adapter"].mode.value,
                "simulated": self.ctx["adapter"].mode.value != "LIVE"}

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
            if not isinstance(body, dict):
                raise ValueError("JSON request body must be an object")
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
            m_apr = APPROVAL_ROUTE_RE.match(path)
            if m_apr:
                return self._approval(unquote(m_apr.group(1)), body, session)
            return self._send(404, {"error": "NOT_FOUND"})
        except AuthError as exc:
            return self._send(401 if str(exc) != "FORBIDDEN" else 403, {"error": self.auth.redact(str(exc))})
        except (ValueError, KeyError, TypeError) as exc:
            return self._send(400, {"error": type(exc).__name__, "message": self.auth.redact(str(exc))})
        except PermissionError as exc:
            return self._send(403, {"error": type(exc).__name__, "message": self.auth.redact(str(exc))})

    def _login(self, body):
        try:
            session = self.auth.login(body.get("token", ""), self.client_address[0])
        except AuthError as exc:
            status = 429 if str(exc) == "LOGIN_RATE_LIMITED" else 401
            return self._send(status, {"error": str(exc)})
        return self._send(200, {"session_id": session.session_id, "role": session.role,
                                "actor_id": session.actor_id, "expires_in": 1800})

    def _create_order(self, body, session):
        filename = body.get("filename", "order.txt")
        if not isinstance(filename, str) or not filename.strip() or ".." in filename or "/" in filename or "\\" in filename:
            raise ValueError("invalid filename")
        ext = Path(filename).suffix.lower()
        if ext in DISALLOWED_UPLOAD_EXTS:
            raise ValueError("disallowed upload file extension: " + ext)
        channel = body.get("channel", "text")
        if not isinstance(channel, str) or channel not in ALLOWED_CHANNELS:
            raise ValueError("unsupported channel")
        raw_b64 = body.get("content_b64", "")
        if not isinstance(raw_b64, str) or len(raw_b64) > MAX_B64_CHARS:
            raise ValueError("content_b64 must be a bounded base64 string")
        try:
            content = base64.b64decode(raw_b64, validate=True)
        except (binascii.Error, ValueError, TypeError) as exc:
            raise ValueError("invalid base64 content_b64") from exc
        if not content:
            raise ValueError("empty evidence content")
        detected = detect_format(filename, content)
        if detected == "invalid" or detected != channel:
            raise ValueError(f"evidence content does not match channel {channel!r} (detected {detected!r})")

        language = body.get("language", "en")
        if not isinstance(language, str):
            raise ValueError("language must be a string")
        sender_ref = body.get("sender_ref", "sharma")
        if not isinstance(sender_ref, str):
            raise ValueError("sender_ref must be a string")
        text_field = body.get("text")
        if text_field is not None and not isinstance(text_field, str):
            raise ValueError("text must be a string")
        if channel == "text" and text_field is not None:
            try:
                decoded = content.decode("utf-8")
            except UnicodeDecodeError as exc:
                raise ValueError("uploaded text content is not valid UTF-8") from exc
            if normalize(decoded) != normalize(text_field):
                raise ValueError("text_override conflicts with uploaded text evidence SHA-256")

        asset = self.ctx["evidence"].save(filename=filename, content=content, channel=channel,
                                          claimed_language=language,
                                          metadata={"sender_ref": sender_ref,
                                                    "transcript": body.get("transcript"),
                                                    "rows": body.get("rows"),
                                                    "language": language,
                                                    "submitted_by": session.actor_id})
        self.ctx["gateway"].create_evidence(asset.to_dict())
        order_id = "ord-" + uuid.uuid4().hex[:10]
        order = self.ctx["orchestrator"].process(
            order_id=order_id, evidence_ids=[asset.evidence_id],
            claimed_language=language,
            sender_ref=sender_ref,
            allow_partial=bool(body.get("allow_partial", False)),
            manual_items=body.get("manual_items"),
            text_override=text_field if channel == "text" else None)
        return self._send(201, order)

    def _audit_blocked(self, order_id: str, actor: str, action: str, order: dict, detail: dict) -> None:
        ev = make_event(order_id, actor, action, {"state": (order.get("lifecycle") or {}).get("state")}, detail)
        self.ctx["gateway"].audit(ev, tool="request_human_approval")

    def _approval(self, order_id, body, session):
        action = body.get("action", "approve")
        if not isinstance(action, str):
            return self._send(400, {"error": "INVALID_ACTION"})
        try:
            order = self.ctx["gateway"].get_order(order_id)
        except KeyError:
            return self._send(404, {"error": "ORDER_NOT_FOUND"})
        actor = session.actor_id
        if session.role != "operator":
            return self._send(403, {"error": "FORBIDDEN"})

        req = order.get("approval_requirement") or {}
        approval_id = req.get("approval_id")
        if not approval_id:
            self._audit_blocked(order_id, actor, "approval_not_applicable", order, {"action": action})
            return self._send(409, {"error": "APPROVAL_NOT_APPLICABLE",
                                    "state": (order.get("lifecycle") or {}).get("state")})

        service = self.ctx["orchestrator"].approvals
        cur_state = (order.get("lifecycle") or {}).get("state", "UNKNOWN")

        if action == "approve":
            if cur_state != "HUMAN_APPROVAL_REQUIRED":
                self._audit_blocked(order_id, actor, "approve_blocked_invalid_state", order, {"state": cur_state})
                return self._send(409, {"error": "INVALID_LIFECYCLE_STATE", "state": cur_state})
            if approval_id not in service.store:
                self._audit_blocked(order_id, actor, "approve_blocked_missing_authority", order, {"approval_id": approval_id})
                return self._send(409, {"error": "APPROVAL_UNAVAILABLE_AFTER_RESTART"})
            try:
                validate_transition(cur_state, "APPROVED")
                record = service.approve(approval_id, actor)
            except (LifecycleError, ValueError, KeyError, PermissionError) as exc:
                self._audit_blocked(order_id, actor, "approve_blocked", order, {"reason": str(exc)})
                return self._send(409, {"error": "APPROVAL_INVALID", "message": str(exc)})
            before = dict(order)
            order = transition_order(order, "APPROVED")
            order["approval_requirement"]["status"] = "APPROVED"
            ev = make_event(order_id, actor, "human_approve", before, order)
            order["audit_trace"].append(ev)
            order["digest"] = canonical_digest(order)
            self.ctx["gateway"].save_human_decision_atomic(
                order=order, approval=record, audit_event=ev, tool="request_human_approval")
            return self._send(200, {"approval_id": approval_id, "status": record["status"],
                                    "actor": actor, "lifecycle": order["lifecycle"]})

        if action == "reject":
            if is_terminal(cur_state) or cur_state in ("EXECUTED_MOCK", "COMPLETED", "REJECTED", "FAILED") or order.get("transaction_status") == "EXECUTED_MOCK":
                self._audit_blocked(order_id, actor, "reject_blocked_terminal", order, {"state": cur_state})
                return self._send(409, {"error": "TERMINAL_STATE_IMMUTABLE", "state": cur_state})
            if approval_id not in service.store:
                self._audit_blocked(order_id, actor, "reject_blocked_missing_authority", order, {"approval_id": approval_id})
                return self._send(409, {"error": "APPROVAL_UNAVAILABLE_AFTER_RESTART"})
            reason = str(body.get("reason", "rejected"))
            try:
                validate_transition(cur_state, "REJECTED")
                record = service.reject(approval_id, actor, reason)
            except (LifecycleError, ValueError, KeyError, PermissionError) as exc:
                self._audit_blocked(order_id, actor, "reject_blocked", order, {"reason": str(exc)})
                return self._send(409, {"error": "REJECT_INVALID", "message": str(exc)})
            before = dict(order)
            order = transition_order(order, "REJECTED")
            order["transaction_status"] = "REJECTED"
            order["approval_requirement"]["status"] = "REJECTED"
            ev = make_event(order_id, actor, "human_reject", before, order)
            order["audit_trace"].append(ev)
            order["digest"] = canonical_digest(order)
            self.ctx["gateway"].save_human_decision_atomic(
                order=order, approval=record, audit_event=ev, tool="request_human_approval")
            return self._send(200, {"approval_id": approval_id, "status": record["status"],
                                    "actor": actor, "lifecycle": order["lifecycle"]})

        if action == "execute":
            if cur_state == "COMPLETED":
                existing_txn = None
                try:
                    existing_txn = self.ctx["gateway"].get_mock_transaction(order_id)
                except KeyError:
                    existing_txn = None
                self._audit_blocked(order_id, actor, "execute_blocked_already_completed", order, {"state": cur_state})
                return self._send(409, {"error": "ORDER_ALREADY_COMPLETED", "order_id": order_id,
                                        "mock_transaction": existing_txn})
            if cur_state != "APPROVED":
                self._audit_blocked(order_id, actor, "execute_blocked_invalid_state", order, {"state": cur_state})
                return self._send(409, {"error": "INVALID_LIFECYCLE_STATE", "state": cur_state})
            if approval_id not in service.store:
                self._audit_blocked(order_id, actor, "execute_blocked_missing_authority", order, {"approval_id": approval_id})
                return self._send(409, {"error": "APPROVAL_UNAVAILABLE_AFTER_RESTART"})
            record = service.get(approval_id)
            try:
                target_order = verify_bound_order_integrity(order)
                validate_approval_record(record, order, expected_epoch=service.authority_epoch)
            except PermissionError as exc:
                self._audit_blocked(order_id, actor, "execute_blocked_invalid_approval", order, {"reason": str(exc)})
                return self._send(403, {"error": "APPROVAL_INVALID", "message": str(exc)})

            idem_key = body.get("idempotency_key")
            if idem_key is None:
                idem_key = str(uuid.uuid4())
            elif not isinstance(idem_key, str) or not idem_key.strip():
                return self._send(400, {"error": "INVALID_IDEMPOTENCY_KEY"})

            existing_key = self.ctx["gateway"].find_mock_transaction_by_key(idem_key)
            if existing_key:
                if existing_key.get("order_id") != order_id or (
                    existing_key.get("order_hash") and existing_key.get("order_hash") != order_hash(target_order)
                ):
                    self._audit_blocked(order_id, actor, "execute_blocked_idempotency_conflict", order, {"key": idem_key})
                    return self._send(409, {"error": "IDEMPOTENCY_CONFLICT",
                                            "message": "idempotency_key bound to different order or payload"})

            # Consume single-use Guard receipt before transitioning through GUARDED -> EXECUTED_MOCK -> COMPLETED.
            gr = order.get("guard_result") or {}
            guard_id = gr.get("guard_id")
            outgoing = order.get("outgoing_message") or {}
            if gr.get("decision") == "BLOCK" or not guard_id or not outgoing.get("text"):
                self._audit_blocked(order_id, actor, "execute_blocked_guard", order, {"guard_decision": gr.get("decision")})
                return self._send(403, {"error": "GUARD_BLOCKED"})
            try:
                receipt_row = self.ctx["receipts"].get(guard_id)
                rdata = receipt_row["data"]
                receipt = GuardReceipt(
                    receipt_id=rdata["receipt_id"], mode=rdata["mode"], decision=rdata["decision"],
                    reason=rdata.get("reason", ""), verdict=rdata.get("verdict"),
                    payload_digest=rdata["payload_digest"], model=rdata.get("model", ""),
                    request_id=rdata.get("request_id"), issued_at=rdata["issued_at"],
                    authoritative=bool(rdata.get("authoritative", False)),
                )
                channel = (order.get("source_references") or [{}])[0].get("format", "text")
                payload = OutboundPayload.from_text(
                    outgoing["text"], recipient=order.get("customer_id") or "unresolved-customer",
                    channel=channel, order_id=order_id, order_version="1",
                    language=order.get("language", "en"),
                )
                send_res = guarded_send(
                    GuardedMessage(payload=payload, receipt=receipt),
                    sender=MockMessaging(),
                    gateway=self.ctx["gateway"],
                    receipt_store=self.ctx["receipts"],
                    allow_test_sends=(self.ctx["adapter"].mode.value == "OFFLINE_TEST"),
                )
            except (GuardReceiptError, ValueError) as exc:
                self._audit_blocked(order_id, actor, "execute_blocked_receipt", order, {"reason": str(exc)})
                return self._send(409, {"error": "GUARD_RECEIPT_INVALID", "message": str(exc)})

            before = dict(order)
            txn = MockOrderAPI().execute(
                order=target_order, approval=record,
                idempotency_key=idem_key,
                gateway=self.ctx["gateway"],
                guard_decision=gr.get("decision"),
                allow_test_decision=(self.ctx["adapter"].mode.value == "OFFLINE_TEST"),
                expected_epoch=service.authority_epoch,
            )
            order = transition_order(order, "GUARDED")
            order = transition_order(order, "EXECUTED_MOCK")
            order = transition_order(order, "COMPLETED")
            order["transaction_status"] = "EXECUTED_MOCK"
            order["mock_transaction"] = txn
            order["outbound_dispatch"] = send_res
            order["guard_receipt_state"] = "CONSUMED"
            ev = make_event(order_id, actor, "human_execute", before, order)
            order["audit_trace"].append(ev)
            order["digest"] = canonical_digest(order)
            self.ctx["gateway"].commit_execution_atomic(
                order=order, txn=txn, audit_event=ev, approval=record, tool="execute_mock_order")
            return self._send(200, order)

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
