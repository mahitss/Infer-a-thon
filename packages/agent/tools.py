"""Typed tool registry. Every consequential write goes through the gateway."""
from __future__ import annotations

import hashlib
import json
import re
import threading
import uuid

from packages.domain.catalogue import Catalogue
from packages.domain.envelopes import FieldEnvelope
from packages.domain.extraction import extract_from_text
from packages.domain.identity import IdentityResolver
from packages.domain.ledger import Ledger
from packages.domain.rules import DecisionEngine
from packages.domain.approvals import order_hash
from packages.matching import Matcher
from packages.messaging import render_reply, prepare_outbound, OutboundBlocked
from packages.integrations import MockOrderAPI, MockMessaging
from packages.domain.audit import make_event
from packages.extraction import (OfflineRows, OfflineTranscript, extract_pdf_content,
                                 extract_text_order_fields)
from packages.extraction.audio import validate_audio
from packages.extraction.image import validate_image
from packages.sie import ExecutionMode

TOOL_NAMES = [
    "receive_order_input", "identify_input_format", "extract_order_fields", "resolve_customer",
    "search_product_catalogue", "match_product_reference", "verify_quantity_and_unit",
    "lookup_inventory", "lookup_customer_credit", "lookup_order_history",
    "evaluate_business_rules", "create_clarification_request", "generate_customer_reply",
    "guard_outgoing_message", "request_human_approval", "execute_mock_order",
    "verify_transaction_status", "generate_order_receipt",
]


class ToolRegistry:
    def __init__(self, ctx):
        self.ctx = ctx
        self.calls = []
        self.steps = 0
        self._reserved_calls = 0
        self._lock = threading.RLock()
        self._thread_local = threading.local()
        self.functions = {
            "receive_order_input": self._receive,
            "identify_input_format": self._format,
            "extract_order_fields": self._extract,
            "resolve_customer": self._customer,
            "search_product_catalogue": self._search,
            "match_product_reference": self._match,
            "verify_quantity_and_unit": self._quantity,
            "lookup_inventory": self._inventory,
            "lookup_customer_credit": self._credit,
            "lookup_order_history": self._history,
            "evaluate_business_rules": self._rules,
            "create_clarification_request": self._clarify,
            "generate_customer_reply": self._reply,
            "guard_outgoing_message": self._guard,
            "request_human_approval": self._approval,
            "execute_mock_order": self._execute,
            "verify_transaction_status": self._verify_txn,
            "generate_order_receipt": self._receipt,
        }
        if set(self.functions) != set(TOOL_NAMES):
            raise RuntimeError("tool registry mismatch")

    @staticmethod
    def _arg_digest(args: dict) -> str:
        payload = json.dumps(args or {}, sort_keys=True, default=str, ensure_ascii=False).encode("utf-8")
        return hashlib.sha256(payload).hexdigest()[:16]

    @staticmethod
    def _redact(text: str) -> str:
        return re.sub(r"Bearer\s+[A-Za-z0-9._-]+", "Bearer [REDACTED]", str(text or ""))

    def _run_with_timeout(self, fn, arg_copy: dict, timeout_s: float):
        if timeout_s <= 0 or getattr(self._thread_local, "inside", False):
            return fn(arg_copy)
        box = {}

        def target():
            self._thread_local.inside = True
            try:
                box["result"] = fn(arg_copy)
            except BaseException as exc:
                box["error"] = exc
            finally:
                self._thread_local.inside = False

        worker = threading.Thread(target=target, daemon=True)
        worker.start()
        worker.join(timeout_s)
        if worker.is_alive():
            raise TimeoutError(f"tool call exceeded {timeout_s:.1f}s timeout")
        if "error" in box:
            raise box["error"]
        return box.get("result")

    def call(self, name: str, args: dict) -> dict:
        if name not in self.functions:
            raise PermissionError("tool not in allowlist: " + name)
        with self._lock:
            max_calls = int(self.ctx.get("max_tool_calls", 24))
            max_steps = int(self.ctx.get("max_execution_steps", 32))
            if self._reserved_calls >= max_calls:
                raise RuntimeError("tool budget exceeded")
            if self.steps >= max_steps:
                raise RuntimeError("execution step budget exceeded")
            self._reserved_calls += 1
            self.steps += 1
            entry = {
                "tool": name,
                "arguments_hash": self._arg_digest(args or {}),
                "status": "RUNNING",
            }
            self.calls.append(entry)

        timeout_s = float(self.ctx.get("tool_timeout_s", 10.0) or 0.0)
        try:
            result = self._run_with_timeout(self.functions[name], dict(args or {}), timeout_s)
            if not isinstance(result, dict):
                entry["status"] = "ERROR"
                raise TypeError("tool result must be an object")
            entry["status"] = result.get("status", "OK")
            return result
        except Exception as exc:
            entry["status"] = "ERROR"
            entry["error"] = f"{type(exc).__name__}: {self._redact(str(exc))}"
            raise

    def _receive(self, args):
        return {"status": "OK", "evidence_id": args["evidence_id"]}

    def _format(self, args):
        return {"status": "OK", "format": args["format"]}

    def _extract(self, args):
        fmt = args.get("format", "text")
        source_ref = args.get("source_ref", "text")
        metadata = args.get("metadata") or {}
        adapter = self.ctx.get("adapter")

        if fmt == "text":
            text = args.get("text", "")
            bundle = extract_text_order_fields(text, source_ref)
            out = bundle.to_dict()
            out["status"] = "OK"
            out["method"] = "DETERMINISTIC_TEXT"
            return out

        if fmt == "pdf":
            try:
                pdf = extract_pdf_content(args.get("content", b""), source_ref)
            except ValueError as exc:
                return {"status": "BLOCKED", "reason": "PDF_EXTRACTION_FAILED: " + str(exc),
                        "items": [], "fields": [], "processing_status": "FAILED",
                        "method": "LOCAL_PDF_TEXT"}
            bundle = extract_text_order_fields(pdf.original_text, source_ref)
            for item in bundle.items:
                item["source_page"] = pdf.notes[-1]
            out = bundle.to_dict()
            out["status"] = "OK"
            out["method"] = "LOCAL_PDF_TEXT"
            out["original_text"] = pdf.original_text
            out["notes"] = pdf.notes
            return out

        if fmt == "audio":
            content, filename = args.get("content", b""), args.get("filename", "audio.wav")
            try:
                validate_audio(content, filename)
            except ValueError as exc:
                return {"status": "BLOCKED", "reason": "INVALID_AUDIO: " + str(exc),
                        "items": [], "fields": [], "processing_status": "FAILED",
                        "method": "SIE_TRANSCRIBE"}
            transcript_obj = None
            if adapter is not None and adapter.mode == ExecutionMode.LIVE:
                transcript_obj = adapter.transcribe_audio(content, filename)
                text = transcript_obj.get("text", "")
                if not text:
                    return {"status": "BLOCKED", "reason": "TRANSCRIPTION_UNAVAILABLE",
                            "items": [], "fields": [], "processing_status": "FAILED",
                            "method": "SIE_TRANSCRIBE"}
            elif metadata.get("transcript") or args.get("manual_items"):
                def _row_line(i):
                    desc = str(i.get("description", "")).strip()
                    if re.search(r"\b\d+\s*(?:cartons?|boxes?|bags?|packs?|packets?|pieces?|pcs?)\b|\b\d+\s+(?:kg|kilo|litre|litres|liter|liters)\b", desc, re.IGNORECASE):
                        return desc
                    qty = i.get("requested_quantity")
                    unit = i.get("unit") or ""
                    return f"{desc} {qty} {unit}".strip() if qty is not None else desc
                fixture_text = metadata.get("transcript") or "\n".join(
                    _row_line(i) for i in args.get("manual_items", []))
                transcript_obj = OfflineTranscript(fixture_text,
                                                   metadata.get("language", "en")).to_result()
                text = transcript_obj.text
            else:
                return {"status": "BLOCKED", "reason": "MANUAL_TRANSCRIPT_REQUIRED",
                        "items": [], "fields": [], "processing_status": "CLARIFICATION_REQUIRED",
                        "method": "OFFLINE_TEST_TRANSCRIPT"}
            bundle = extract_text_order_fields(text, source_ref)
            out = bundle.to_dict()
            out["status"] = "OK"
            out["method"] = "SIE_TRANSCRIBE" if adapter and adapter.mode == ExecutionMode.LIVE \
                else "OFFLINE_TEST_TRANSCRIPT"
            out["transcription_metadata"] = transcript_obj.to_dict() if transcript_obj else None
            return out

        if fmt == "image":
            content, filename = args.get("content", b""), args.get("filename", "image.png")
            try:
                validate_image(content, filename)
            except ValueError as exc:
                return {"status": "BLOCKED", "reason": "INVALID_IMAGE: " + str(exc),
                        "items": [], "fields": [], "processing_status": "FAILED",
                        "method": "SIE_VISION"}
            extraction = None
            if adapter is not None and adapter.mode == ExecutionMode.LIVE:
                extraction = adapter.understand_image(content, "png" if filename.lower().endswith(".png") else "jpeg")
                text = extraction.get("text", "")
                if not text:
                    return {"status": "BLOCKED", "reason": "IMAGE_EXTRACTION_UNAVAILABLE",
                            "items": [], "fields": [], "processing_status": "FAILED",
                            "method": "SIE_VISION"}
            elif metadata.get("rows") or args.get("manual_items"):
                fixture_rows = metadata.get("rows") or args.get("manual_items", [])
                extraction = OfflineRows(fixture_rows, metadata.get("language", "en")).to_result()
                def _img_line(r):
                    desc = str(r.get("description", "")).strip()
                    if re.search(r"\b\d+\s*(?:cartons?|boxes?|bags?|packs?|packets?|pieces?|pcs?)\b|\b\d+\s+(?:kg|kilo|litre|litres|liter|liters)\b", desc, re.IGNORECASE):
                        return desc
                    qty = r.get("requested_quantity")
                    unit = r.get("unit") or ""
                    return f"{desc} {qty} {unit}".strip() if qty is not None else desc
                text = "\n".join(_img_line(r) for r in fixture_rows)
            else:
                return {"status": "BLOCKED", "reason": "MANUAL_ENTRY_REQUIRED",
                        "items": [], "fields": [], "processing_status": "CLARIFICATION_REQUIRED",
                        "method": "OFFLINE_TEST_ROWS"}
            bundle = extract_text_order_fields(text, source_ref)
            out = bundle.to_dict()
            out["status"] = "OK"
            out["method"] = "SIE_VISION" if adapter and adapter.mode == ExecutionMode.LIVE \
                else "OFFLINE_TEST_ROWS"
            out["image_metadata"] = extraction.to_dict() if extraction else None
            return out

        return {"status": "BLOCKED", "reason": "UNSUPPORTED_FORMAT", "items": [],
                "fields": [], "processing_status": "FAILED", "method": "NONE"}

    def _customer(self, args):
        result = self.ctx["identity"].resolve(args.get("sender_ref", ""))
        result["status"] = result["status"] if result["status"] == "RESOLVED" else "OK"
        return result

    def _search(self, args):
        return {"status": "OK", "candidates": self.ctx["catalogue"].search(args.get("description", ""))[:3]}

    def _match(self, args):
        result = self.ctx["matcher"].match(args.get("description", ""))
        data = result.to_dict()
        data["status"] = "OK"
        return data

    def _quantity(self, args):
        qty = args.get("quantity")
        ok = type(qty) is int and qty > 0
        return {"status": "OK", "valid": ok, "reason": None if ok else "INVALID_QUANTITY"}

    def _inventory(self, args):
        return {"status": "OK", "fact": self.ctx["ledger"].inventory_for(args["sku"]).to_dict()}

    def _credit(self, args):
        return {"status": "OK", "fact": self.ctx["ledger"].credit_for(args["customer_id"]).to_dict()}

    def _history(self, args):
        return {"status": "OK", "history": self.ctx.get("history", [])}

    def _rules(self, args):
        decision = self.ctx["engine"].evaluate(**args)
        return {"status": "OK", **decision.to_dict()}

    def _clarify(self, args):
        return {"status": "OK", "fields": args.get("fields", []), "questions": args.get("questions", [])}

    def _reply(self, args):
        reply = render_reply(decision=args["decision"], language=args["language"], values=args["values"])
        return {"status": "OK", "text": reply, "language": args["language"]}

    def _guard(self, args):
        result = self.ctx["adapter"].guard(args["text"])
        result["status"] = "OK"
        return result

    def _approval(self, args):
        service = self.ctx["approvals"]
        record = service.request(args["approval_id"], args["order_id"],
                                 args["canonical_order"], args.get("approver_role", "REVIEWER"))
        self.ctx["gateway"].save_approval(record)
        self.ctx["gateway"].audit(make_event(args["order_id"], "agent", "request_human_approval",
                                             {}, {"approval_id": args["approval_id"]}))
        return {"status": "OK", "approval": record}

    def _execute(self, args):
        txn = MockOrderAPI().execute(order=args["order"], approval=args["approval"],
                                     idempotency_key=args["idempotency_key"],
                                     gateway=self.ctx["gateway"],
                                     guard_decision=args["guard_decision"])
        return {"status": "OK", "transaction": txn}

    def _verify_txn(self, args):
        return {"status": "OK", "transaction": self.ctx["gateway"].get_mock_transaction(args["order_id"])}

    def _receipt(self, args):
        if "envelope" in args:
            raise PermissionError(
                "direct unguarded outbox envelope rejected; receipt generation requires canonical order_id"
            )
        order_id = str(args.get("order_id") or "").strip()
        if not order_id:
            raise PermissionError("order_id is required to generate an order receipt")
        gateway = self.ctx.get("gateway")
        adapter = self.ctx.get("adapter")
        if gateway is None or adapter is None:
            raise PermissionError("gateway and guard adapter required for receipt dispatch")
        order = gateway.get_order(order_id)
        lc_state = (order.get("lifecycle") or {}).get("state")
        if lc_state not in ("APPROVED", "GUARDED", "EXECUTED_MOCK", "COMPLETED"):
            raise PermissionError("order lifecycle state not authorized for receipt: " + str(lc_state))
        if order.get("decision") not in ("HUMAN_APPROVAL_REQUIRED", "PARTIAL_FULFILMENT", "ACCEPT"):
            raise PermissionError("order decision not authorized for receipt: " + str(order.get("decision")))
        recipient = order.get("customer_id")
        if not recipient:
            raise PermissionError("validated customer recipient required")
        if args.get("recipient") and args.get("recipient") != recipient:
            raise PermissionError("recipient mismatch against canonical order")

        with gateway.db.connect() as conn:
            existing_outbox = conn.execute(
                "SELECT message_id, order_id, guard_id FROM outbox WHERE order_id=? ORDER BY created_at LIMIT 1",
                (order_id,),
            ).fetchone()
        if existing_outbox:
            return {"status": "OK", "idempotent": True,
                    "receipt": {"order_id": order_id, "message_id": existing_outbox["message_id"],
                                "guard_id": existing_outbox["guard_id"], "mode": "MOCK", "simulated": True}}

        from packages.messaging import ReceiptStore, guarded_send
        items = order.get("items") or []
        first = items[0] if items else {}
        price = first.get("price") or {}
        values = {
            "order_id": order_id,
            "sku": first.get("sku", ""),
            "quantity": first.get("requested_quantity", 0),
            "unit": first.get("unit", "pack"),
            "price": price.get("display", "") if isinstance(price, dict) else "",
        }
        lang = order.get("language", "en")
        reply_text = render_reply(decision=order["decision"], language=lang, values=values)
        channel = (order.get("source_references") or [{}])[0].get("format", "text")
        store = ReceiptStore(gateway.db)
        guarded = prepare_outbound(
            text=reply_text,
            recipient=recipient,
            channel=channel,
            order_id=order_id,
            order_version="receipt",
            language=lang,
            canonical_values=values,
            adapter=adapter,
            receipt_store=store,
        )
        sent = guarded_send(
            guarded,
            sender=MockMessaging(),
            gateway=gateway,
            receipt_store=store,
            allow_test_sends=(adapter.mode == ExecutionMode.OFFLINE_TEST),
        )
        gateway.audit(make_event(order_id, "agent", "generate_order_receipt",
                                 {"order_id": order_id}, {"message_id": sent["message_id"], "simulated": True}),
                      tool="generate_order_receipt")
        return {"status": "OK", "receipt": {**sent, "order_id": order_id, "simulated": True}}
