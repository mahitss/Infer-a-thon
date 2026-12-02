"""One bounded orchestrating agent. All writes go through the tool gateway."""
from __future__ import annotations

import uuid
from datetime import datetime, timezone

from packages.domain.audit import make_event
from packages.domain.catalogue import Catalogue
from packages.domain.identity import IdentityResolver
from packages.domain.lifecycle import advance, validate_transition
from packages.domain.ledger import Ledger
from packages.domain.rules import DecisionEngine
from packages.domain.approvals import ApprovalService
from packages.domain.orders import build_canonical_order, canonical_digest
from packages.domain.validation import validate
from packages.matching import Matcher
from packages.messaging import prepare_outbound, OutboundBlocked, ReceiptStore

from .tools import ToolRegistry

LANGUAGES = {"en", "hi", "hinglish"}


class Orchestrator:
    def __init__(self, gateway, evidence_store, adapter, schema: dict = None,
                 history: list = None, receipt_store=None):
        self.gateway = gateway
        self.evidence_store = evidence_store
        self.adapter = adapter
        self.schema = schema or {}
        self.catalogue = Catalogue()
        self.matcher = Matcher(self.catalogue)
        self.identity = IdentityResolver()
        self.ledger = Ledger()
        self.engine = DecisionEngine()
        self.approvals = ApprovalService()
        self.history = history or []
        self.receipt_store = receipt_store or ReceiptStore(gateway.db)

    def _ctx(self, max_tool_calls=24):
        return {"gateway": self.gateway, "catalogue": self.catalogue, "matcher": self.matcher,
                "identity": self.identity, "ledger": self.ledger, "engine": self.engine,
                "approvals": self.approvals, "adapter": self.adapter, "history": self.history,
                "max_tool_calls": max_tool_calls, "max_execution_steps": max_tool_calls + 8}

    def process(self, *, order_id: str, evidence_ids: list, claimed_language: str = "en",
                sender_ref: str = "sharma", allow_partial: bool = False,
                manual_items: list = None, text_override: str = None) -> dict:
        tools = ToolRegistry(self._ctx())
        trace = []
        language = claimed_language if claimed_language in LANGUAGES else "en"
        source_refs = []
        extracted_items = []
        clarification_fields = []
        processing_statuses = []
        extraction_methods = []
        extraction_notes = []
        extraction_fields = []

        for evidence_id in evidence_ids:
            asset = self.gateway.get_evidence(evidence_id)
            source_refs.append({"evidence_id": evidence_id, "sha256": asset["sha256"],
                                "format": asset["format"],
                                "fixture_marker": "SYNTHETIC_TEST_DATA"})
            tools.call("identify_input_format", {"format": asset["format"]})
            metadata = asset.get("metadata") or {}
            if asset["format"] == "text":
                raw = self.evidence_store.read(asset)
                text = text_override if text_override is not None else raw.decode("utf-8")
                extract_args = {"format": "text", "text": text, "source_ref": evidence_id,
                                "metadata": metadata}
            else:
                extract_args = {"format": asset["format"], "content": self.evidence_store.read(asset),
                                "filename": metadata.get("original_filename", "evidence.bin"),
                                "source_ref": evidence_id, "metadata": metadata,
                                "manual_items": manual_items or []}
            result = tools.call("extract_order_fields", extract_args)
            extracted_items.extend(result["items"])
            processing_statuses.append(result.get("processing_status", "FAILED"))
            extraction_methods.append(result.get("method", "NONE"))
            extraction_notes.extend(result.get("notes", []))
            extraction_fields.extend(result.get("fields", []))
            if result.get("processing_status") in ("FAILED", "CLARIFICATION_REQUIRED"):
                clarification_fields.append("transcript_or_item_rows")
            if result.get("reason"):
                clarification_fields.append(result["reason"])

        identity = tools.call("resolve_customer", {"sender_ref": sender_ref})
        customer_id = identity.get("customer_id")
        if identity.get("status") != "RESOLVED" or not customer_id:
            clarification_fields.append("customer_identity")

        matched_items = []
        needs_clarification = False
        for item in extracted_items:
            match = tools.call("match_product_reference", {"description": item["description"]})
            qok = tools.call("verify_quantity_and_unit", {
                "quantity": item["requested_quantity"], "unit": item["unit"]})
            if not qok["valid"]:
                clarification_fields.append("quantity")
            if match["match_result"] != "MATCH_CONFIRMED":
                needs_clarification = True
                clarification_fields.append("item_reference:" + item["description"])
                match["sku"] = item.get("sku_hint")
            row = self.catalogue.by_sku(match["sku"]) if match["sku"] else None
            if row and item.get("unit"):
                allowed_units = {row.unit.lower(), "carton", "box", "pack", "bag", "piece"}
                if str(item["unit"]).lower() not in allowed_units:
                    needs_clarification = True
                    clarification_fields.append("unit_incompatible:" + str(item["unit"]))
            matched_items.append({
                "sku": match["sku"],
                "original_customer_description": item["description"],
                "normalized_description": item["description"].lower(),
                "requested_quantity": item["requested_quantity"],
                "unit": item["unit"],
                "price": item.get("price") or (row.to_dict() if row else {}).get("price_minor", {}),
                "match_result": match["match_result"],
                "confidence_band": match["confidence_band"],
                "confidence_category": match["confidence_category"],
                "candidates": match["candidates"],
                "field": item.get("field"),
                "verification_status": "CANDIDATE" if needs_clarification else "DETERMINISTIC_VERIFIED",
            })

        if not matched_items:
            clarification_fields.append("order_items")
            needs_clarification = True

        inventory = [tools.call("lookup_inventory", {"sku": i["sku"]})["fact"]
                     for i in matched_items if i["sku"]]
        credit = tools.call("lookup_customer_credit", {"customer_id": customer_id or "UNKNOWN"})["fact"]
        history = tools.call("lookup_order_history", {})["history"]

        if needs_clarification or clarification_fields:
            decision = {"decision": "CLARIFICATION_REQUIRED", "rule_codes": ["SYN-AMB-01"],
                        "reasons": ["Unresolved item, quantity or sender identity"], "total": None}
        else:
            decision = tools.call("evaluate_business_rules", {
                "items": matched_items, "customer": credit, "inventory": inventory,
                "credit": credit, "history": history, "allow_partial": allow_partial})

        decision_value = decision["decision"]
        shows_commercial_values = decision_value in {"HUMAN_APPROVAL_REQUIRED", "PARTIAL_FULFILMENT", "ACCEPT"}
        price_display = ""
        if shows_commercial_values and matched_items:
            p = matched_items[0].get("price")
            price_display = p.get("display", "") if isinstance(p, dict) else ""
        values = {"order_id": order_id,
                  "sku": matched_items[0]["sku"] if shows_commercial_values and matched_items else "",
                  "quantity": matched_items[0]["requested_quantity"] if matched_items else 0,
                  "unit": matched_items[0]["unit"] if matched_items else "pack",
                  "price": price_display,
                  "fields": ", ".join(clarification_fields) or "the item name and pack size"}
        reply = tools.call("generate_customer_reply", {
            "decision": decision_value, "language": language, "values": values})

        approval = {"required": bool(decision.get("approval_required")), "approval_id": None, "status": None}
        if approval["required"]:
            approval_id = "apr-" + uuid.uuid4().hex[:10]
            canonical_preview = {"order_id": order_id, "items": matched_items,
                                 "decision": decision_value, "total": decision.get("total")}
            rec = tools.call("request_human_approval", {
                "approval_id": approval_id, "order_id": order_id,
                "canonical_order": canonical_preview})["approval"]
            approval.update(approval_id=approval_id, status=rec["status"],
                            expires_at=rec["expires_at"], bound_order=canonical_preview)

        channel = source_refs[0].get("format", "text") if source_refs else "text"
        try:
            guarded = prepare_outbound(
                text=reply["text"], recipient=customer_id or "unresolved-customer",
                channel=channel, order_id=order_id, order_version="1", language=language,
                canonical_values=values, adapter=self.adapter,
                receipt_store=self.receipt_store)
            receipt = guarded.receipt
            guard_result = {
                "guard_id": receipt.receipt_id, "decision": receipt.decision,
                "reason": receipt.reason, "verdict": receipt.verdict,
                "categories": [], "model": receipt.model, "mode": receipt.mode,
                "request_id": receipt.request_id, "authoritative": receipt.authoritative,
                "payload_digest": receipt.payload_digest,
            }
            outgoing = {"text": guarded.payload.text(), "language": language,
                        "value_parity_verified": True, "mode": receipt.mode,
                        "guard_mode": receipt.mode,
                        "guard_authoritative": receipt.authoritative,
                        "payload_digest": receipt.payload_digest}
        except OutboundBlocked as exc:
            guard_result = {"guard_id": "grd-blocked", "verdict": None,
                            "reason": str(exc), "decision": "BLOCK",
                            "mode": self.adapter.mode.value, "authoritative": False}
            outgoing = {"text": None, "language": language,
                        "value_parity_verified": False, "mode": self.adapter.mode.value}

        audit = make_event(order_id, "agent", "process", {}, {"decision": decision_value})
        order = build_canonical_order(
            order_id=order_id, customer_id=customer_id, language=language,
            source_references=source_refs, items=matched_items, decision=decision,
            reasons=decision.get("reasons", []),
            clarification_requirements=sorted(set(clarification_fields)),
            approval_requirement=approval, outgoing_message=outgoing,
            guard_result=guard_result,
            transaction_status="PENDING_APPROVAL" if approval["required"] else (
                "CLARIFICATION_REQUIRED" if decision_value == "CLARIFICATION_REQUIRED" else "HOLD"),
            audit_trace=[audit], agent_trace=tools.calls)
        final_state = {"CLARIFICATION_REQUIRED": "CLARIFICATION_REQUIRED",
                       "HOLD": "HOLD", "REJECT": "REJECTED",
                       "HUMAN_APPROVAL_REQUIRED": "HUMAN_APPROVAL_REQUIRED"}.get(
            decision_value, "FAILED")
        history = ["RECEIVED", "EVIDENCE_STORED", "FORMAT_IDENTIFIED", "CONTENT_EXTRACTED",
                   "FIELDS_VALIDATED", "CUSTOMER_RESOLVED", "PRODUCTS_MATCHED",
                   "RULES_EVALUATED", "DECISION_MADE"]
        try:
            history = advance(history, final_state)
        except Exception:
            history = ["RECEIVED", "EVIDENCE_STORED", "FORMAT_IDENTIFIED",
                       "CONTENT_EXTRACTED", "FIELDS_VALIDATED",
                       "CLARIFICATION_REQUIRED" if clarification_fields else "FAILED"]
            final_state = history[-1]
        order["lifecycle"] = {"state": final_state, "history": history}

        order["processing_status"] = ("PARTIALLY_EXTRACTED"
                                      if any(s != "EXTRACTED" for s in processing_statuses)
                                      else "EXTRACTED")
        order["extraction"] = {
            "statuses": processing_statuses,
            "methods": extraction_methods,
            "fields": extraction_fields,
            "notes": extraction_notes,
            "language": language,
            "guard_mode": order["guard_result"].get("mode"),
        }
        order["digest"] = canonical_digest(order)
        if self.schema:
            errors = validate(order, self.schema)
            if errors:
                raise ValueError("canonical schema violation: " + "; ".join(errors[:3]))
        self.gateway.save_order(order)
        self.gateway.save_guard_result(order_id, guard_result)
        self.gateway.save_run("run-" + uuid.uuid4().hex[:8], order_id, decision_value, tools.calls)
        # Outbound sending is intentionally NOT performed here. It requires a
        # separate guarded_send() call that re-verifies the exact payload.
        return order
