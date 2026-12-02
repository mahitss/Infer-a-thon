"""Typed tool registry. Every consequential write goes through the gateway."""
from __future__ import annotations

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

    def call(self, name: str, args: dict) -> dict:
        if name not in self.functions:
            raise PermissionError("tool not in allowlist: " + name)
        if len(self.calls) >= self.ctx.get("max_tool_calls", 24):
            raise RuntimeError("tool budget exceeded")
        result = self.functions[name](dict(args or {}))
        self.calls.append({"tool": name, "arguments_hash": str(hash(str(sorted((args or {}).items())))),
                           "status": result.get("status", "OK")})
        if not isinstance(result, dict):
            raise TypeError("tool result must be an object")
        return result

    def _receive(self, args):
        return {"status": "OK", "evidence_id": args["evidence_id"]}

    def _format(self, args):
        return {"status": "OK", "format": args["format"]}

    def _extract(self, args):
        text = args.get("text", "")
        if args.get("manual_items"):
            items = list(args["manual_items"])
            for item in items:
                item.setdefault("field", FieldEnvelope(
                    value=item.get("description", ""), type="item_code",
                    source_ref=args.get("source_ref", "manual"),
                    source_span={"start": 0, "end": 0},
                    extraction_method="MANUAL", verification_status="CANDIDATE").to_dict())
            return {"status": "OK", "items": items, "amounts": [], "dates": [], "method": "MANUAL_ENTRY"}
        data = extract_from_text(text, args.get("source_ref", "text"))
        data["status"] = "OK"
        data["method"] = "DETERMINISTIC"
        return data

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
        self.ctx["gateway"].write_outbox(args["envelope"])
        return {"status": "OK", "receipt": {"order_id": args["envelope"]["order_id"], "mode": "MOCK"}}
