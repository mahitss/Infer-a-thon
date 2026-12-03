"""One bounded orchestrating agent. All writes go through the tool gateway."""
from __future__ import annotations

import re
import uuid
from datetime import datetime, timezone

from packages.domain.audit import make_event
from packages.domain.catalogue import Catalogue, normalize
from packages.domain.identity import IdentityResolver
from packages.domain.lifecycle import advance, outcome_to_lifecycle_state
from packages.domain.ledger import Ledger
from packages.domain.money import Money
from packages.domain.rules import DecisionEngine
from packages.domain.approvals import ApprovalService, commercial_projection
from packages.domain.orders import build_canonical_order, canonical_digest
from packages.domain.validation import validate
from packages.extraction.text import normalize_unit
from packages.matching import Matcher
from packages.messaging import prepare_outbound, OutboundBlocked, ReceiptStore

from .tools import ToolRegistry

LANGUAGES = {"en", "hi", "hinglish"}

STAGE_LABELS = {
    "RECEIVED": "Order received",
    "VALIDATING": "Checking file type",
    "VALIDATED": "File type checked",
    "PROCESSING": "Reading the order",
    "TRANSCRIPTION_REQUESTED": "Voice transcription requested",
    "TRANSCRIPT_RECEIVED": "Voice transcript received",
    "MANUAL_TRANSCRIPT_REQUIRED": "Voice note needs a typed transcript",
    "OCR_REQUESTED": "Photo OCR requested",
    "TEXT_EXTRACTED": "Text extracted",
    "ITEM_SEGMENTED": "Items separated",
    "MANUAL_ENTRY_REQUIRED": "Photo needs manual item entry",
    "PAGE_PROVENANCE": "Page references preserved",
    "TABLE_EXTRACTION_UNAVAILABLE": "Table extraction not verified",
    "FIELDS_EXTRACTED": "Order fields extracted",
    "FIELDS_VALIDATED": "Order fields checked",
    "EXTRACTED": "Order details ready",
    "PARTIALLY_EXTRACTED": "Some details still missing",
    "REVIEW_REQUIRED": "Needs operator review",
    "FAILED": "Could not read this file",
}


def _stage(stage: str, status: str, detail: str, mode: str) -> dict:
    return {"stage": stage, "label": STAGE_LABELS.get(stage, stage),
            "status": status, "detail": detail, "mode": mode}


def build_processing_stages(formats: list, results: list, mode: str) -> list:
    """Real processing stages derived from actual extraction outcomes only."""
    stages = [_stage("RECEIVED", "done", "Evidence saved", mode),
              _stage("VALIDATING", "done", "File validation started", mode),
              _stage("VALIDATED", "done", "File validation passed", mode),
              _stage("PROCESSING", "done", "Extraction started", mode)]
    for fmt, result in zip(formats, results):
        status = result.get("processing_status", "FAILED")
        method = result.get("method", "NONE")
        if fmt == "audio":
            stages.append(_stage("TRANSCRIPTION_REQUESTED", "done",
                                 "Whisper adapter requested", mode))
            stages.append(_stage("TRANSCRIPT_RECEIVED" if status not in ("FAILED",)
                                 else "MANUAL_TRANSCRIPT_REQUIRED",
                                 "done" if status not in ("FAILED",) else "blocked",
                                 "Method: " + method, mode))
        elif fmt == "image":
            stages.append(_stage("OCR_REQUESTED", "done", "GLM-OCR adapter requested", mode))
            stages.append(_stage("TEXT_EXTRACTED" if status not in ("FAILED",)
                                 else "MANUAL_ENTRY_REQUIRED",
                                 "done" if status not in ("FAILED",) else "blocked",
                                 "Printed text only; handwriting not supported", mode))
            stages.append(_stage("ITEM_SEGMENTED", "done" if result.get("items") else "pending",
                                 str(len(result.get("items", []))) + " item rows", mode))
        elif fmt == "pdf":
            stages.append(_stage("TEXT_EXTRACTED", "done", "Local born-digital text extraction", mode))
            stages.append(_stage("PAGE_PROVENANCE", "done", "Page references retained", mode))
            stages.append(_stage("TABLE_EXTRACTION_UNAVAILABLE", "pending",
                                 "Scanned PDF / table extraction not validated", mode))
        else:
            stages.append(_stage("TEXT_EXTRACTED", "done", "Deterministic text parser", mode))
        stages.append(_stage("FIELDS_EXTRACTED", "done" if result.get("fields") else "pending",
                             str(len(result.get("fields", []))) + " fields", mode))
        stages.append(_stage("FIELDS_VALIDATED", "done" if status == "EXTRACTED" else "pending",
                             status, mode))
    return stages


class Orchestrator:
    def __init__(self, gateway, evidence_store, adapter, schema: dict = None,
                 history: list = None, receipt_store=None, approvals=None):
        self.gateway = gateway
        self.evidence_store = evidence_store
        self.adapter = adapter
        self.schema = schema or {}
        self.catalogue = Catalogue()
        self.matcher = Matcher(self.catalogue)
        self.identity = IdentityResolver()
        self.ledger = Ledger()
        self.engine = DecisionEngine(self.catalogue)
        self.approvals = approvals or ApprovalService()
        if hasattr(self.gateway, "__dict__"):
            self.gateway.expected_approval_epoch = self.approvals.authority_epoch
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
        language_supported = claimed_language in LANGUAGES
        language = claimed_language if language_supported else "en"
        source_refs = []
        provenance_links = []
        extracted_items = []
        clarification_fields = []
        clarification_prompt_labels = []
        if not language_supported:
            clarification_fields.append("unsupported_language:" + str(claimed_language))
            clarification_prompt_labels.append("unsupported_language")
        processing_statuses = []
        extraction_methods = []
        extraction_notes = []
        extraction_fields = []
        extraction_results = []
        input_formats = []

        lc_history = advance([], "RECEIVED")

        for evidence_id in evidence_ids:
            asset = self.gateway.get_evidence(evidence_id)
            input_formats.append(asset["format"])
            source_refs.append({"evidence_id": evidence_id, "sha256": asset["sha256"],
                                "format": asset["format"],
                                "fixture_marker": "SYNTHETIC_TEST_DATA"})
            if lc_history[-1] == "RECEIVED":
                lc_history = advance(lc_history, "EVIDENCE_STORED")
            tools.call("identify_input_format", {"format": asset["format"]})
            if lc_history[-1] == "EVIDENCE_STORED":
                lc_history = advance(lc_history, "FORMAT_IDENTIFIED")
            metadata = asset.get("metadata") or {}
            raw_bytes = self.evidence_store.read(asset)
            if asset["format"] == "text":
                try:
                    raw_text = raw_bytes.decode("utf-8")
                except UnicodeDecodeError as exc:
                    raise ValueError("uploaded text evidence is not valid UTF-8") from exc
                if text_override is not None and normalize(text_override) != normalize(raw_text):
                    raise ValueError("text_override conflicts with uploaded text evidence SHA-256")
                extract_args = {"format": "text", "text": raw_text, "source_ref": evidence_id,
                                "metadata": metadata}
            else:
                extract_args = {"format": asset["format"], "content": raw_bytes,
                                "filename": metadata.get("original_filename", "evidence.bin"),
                                "source_ref": evidence_id, "metadata": metadata,
                                "manual_items": manual_items or []}
            result = tools.call("extract_order_fields", extract_args)
            extraction_results.append(result)
            extracted_items.extend(result["items"])
            p_status = result.get("processing_status", "FAILED")
            processing_statuses.append(p_status)
            extraction_methods.append(result.get("method", "NONE"))
            extraction_notes.extend(result.get("notes", []))
            extraction_fields.extend(result.get("fields", []))
            derived_text = result.get("original_text")
            if derived_text and asset["format"] != "text" and hasattr(self.evidence_store, "save_derived"):
                d_asset = self.evidence_store.save_derived(
                    parent_evidence_id=evidence_id,
                    parent_sha256=asset["sha256"],
                    text=derived_text,
                    derivation=result.get("method", "EXTRACTION"),
                    claimed_language=claimed_language,
                )
                self.gateway.create_evidence(d_asset.to_dict())
                provenance_links.append({
                    "parent_evidence_id": evidence_id,
                    "parent_sha256": asset["sha256"],
                    "derived_evidence_id": d_asset.evidence_id,
                    "derived_sha256": d_asset.sha256,
                    "derivation": result.get("method", "EXTRACTION"),
                })
            if p_status == "FAILED":
                clarification_fields.append("unreadable_evidence")
                clarification_prompt_labels.append("order_items")
            elif p_status == "CLARIFICATION_REQUIRED":
                clarification_fields.append("transcript_or_item_rows")
                clarification_prompt_labels.append("transcript_or_item_rows")
            if result.get("reason"):
                clarification_fields.append(result["reason"])

        if any(s == "FAILED" for s in processing_statuses):
            lc_history = advance(lc_history, "FAILED")
            decision = {"decision": "HOLD", "rule_codes": ["SYN-EXT-FAIL"],
                        "reasons": ["Input evidence extraction failed"], "total": None,
                        "approval_required": False}
            values = {"order_id": order_id, "sku": "", "quantity": 0, "unit": "pack",
                      "price": "", "fields": ", ".join(clarification_prompt_labels) or "the order file"}
            reply = tools.call("generate_customer_reply", {
                "decision": "HOLD", "language": language, "values": values})
            guard_result = {"guard_id": "grd-skipped-failed", "verdict": None,
                            "reason": "EXTRACTION_FAILED", "decision": "BLOCK",
                            "mode": self.adapter.mode.value, "authoritative": False}
            outgoing = {"text": None, "language": language,
                        "value_parity_verified": False, "mode": self.adapter.mode.value}
            audit = make_event(order_id, "agent", "process", {}, {"decision": "FAILED"})
            order = build_canonical_order(
                order_id=order_id, customer_id=None, language=language,
                source_references=source_refs, items=[], decision=decision,
                reasons=decision["reasons"],
                clarification_requirements=sorted(set(clarification_fields)),
                approval_requirement={"required": False, "approval_id": None, "status": None},
                outgoing_message=outgoing, guard_result=guard_result,
                transaction_status="FAILED", audit_trace=[audit], agent_trace=tools.calls)
            order["claimed_language"] = claimed_language
            order["language_supported"] = language_supported
            order["provenance"] = provenance_links
            order["processing_stages"] = build_processing_stages(
                input_formats, extraction_results, self.adapter.mode.value)
            order["lifecycle"] = {"state": "FAILED", "history": lc_history}
            order["processing_status"] = "FAILED"
            order["processing_stages"].append(
                _stage("FAILED", "blocked", "FAILED", self.adapter.mode.value))
            order["extraction"] = {
                "statuses": processing_statuses, "methods": extraction_methods,
                "fields": extraction_fields, "notes": extraction_notes,
                "language": language, "guard_mode": guard_result["mode"],
            }
            order["digest"] = canonical_digest(order)
            self.gateway.save_order(order)
            self.gateway.save_guard_result(order_id, guard_result)
            self.gateway.save_run("run-" + uuid.uuid4().hex[:8], order_id, "FAILED", tools.calls)
            return order

        lc_history = advance(lc_history, "CONTENT_EXTRACTED")
        lc_history = advance(lc_history, "FIELDS_VALIDATED")

        identity = tools.call("resolve_customer", {"sender_ref": sender_ref})
        customer_id = identity.get("customer_id")
        if identity.get("status") != "RESOLVED" or not customer_id:
            clarification_fields.append("customer_identity")
            clarification_prompt_labels.append("customer_identity")

        lc_history = advance(lc_history, "CUSTOMER_RESOLVED")

        matched_items = []
        needs_clarification = False
        if "NEGATION_OR_CANCELLATION" in extraction_notes:
            needs_clarification = True
            clarification_fields.append("order_negation_or_cancellation")
            clarification_prompt_labels.append("order_cancellation")
        if "QUANTITY_CONFLICT" in extraction_notes:
            needs_clarification = True
            clarification_fields.append("quantity_conflict")
            clarification_prompt_labels.append("quantity")

        for item in extracted_items:
            item_clarify = False
            match = tools.call("match_product_reference", {"description": item["description"]})
            qok = tools.call("verify_quantity_and_unit", {
                "quantity": item["requested_quantity"], "unit": item["unit"]})
            if not qok["valid"]:
                item_clarify = True
                clarification_fields.append("quantity")
                clarification_prompt_labels.append("quantity")
            if item.get("negated"):
                item_clarify = True
                clarification_fields.append("negated_item")
                clarification_prompt_labels.append("order_cancellation")
            if item.get("quantity_conflict"):
                item_clarify = True
                clarification_fields.append("quantity_conflict")
                clarification_prompt_labels.append("quantity")
            if match["match_result"] != "MATCH_CONFIRMED":
                item_clarify = True
                clarification_fields.append("item_reference:" + re.sub(r"\s+", " ", str(item["description"]))[:40])
                clarification_prompt_labels.append("item_reference")
                match["sku"] = item.get("sku_hint")
            row = self.catalogue.by_sku(match["sku"]) if match["sku"] else None
            unit_norm = normalize_unit(item.get("unit"))
            conversion_factor = 1
            if row and unit_norm:
                base_unit = normalize_unit(row.unit)
                if unit_norm == base_unit:
                    conversion_factor = 1
                elif unit_norm == "carton" and row.units_per_carton >= 1:
                    conversion_factor = row.units_per_carton
                else:
                    item_clarify = True
                    safe_unit = re.sub(r"[^a-zA-Z0-9_-]", "", unit_norm) or "unknown"
                    clarification_fields.append("unit_incompatible:" + safe_unit)
                    clarification_prompt_labels.append("unit")
            req_qty = item["requested_quantity"]
            eff_qty = (req_qty * conversion_factor) if (isinstance(req_qty, int) and req_qty > 0) else req_qty
            if isinstance(item.get("price"), dict) and item["price"]:
                item_price = item["price"]
            elif row is not None:
                item_price = {"amount_minor": row.price_minor, "currency": "INR",
                              "exponent": 2, "display": row.to_dict()["price_display"]}
            else:
                item_price = {"amount_minor": 0, "currency": "INR", "exponent": 2, "display": "INR 0.00"}
            if item_clarify:
                needs_clarification = True
            matched_items.append({
                "sku": match["sku"],
                "original_customer_description": item["description"],
                "normalized_description": item["description"].lower(),
                "requested_quantity": req_qty,
                "effective_quantity": eff_qty,
                "conversion_factor": conversion_factor,
                "base_unit": normalize_unit(row.unit) if row else unit_norm,
                "unit": unit_norm or (normalize_unit(row.unit) if row else ""),
                "price": item_price,
                "catalogue_status": row.status if row else "UNKNOWN",
                "match_result": match["match_result"],
                "confidence_band": match["confidence_band"],
                "confidence_category": match["confidence_category"],
                "candidates": match["candidates"],
                "field": item.get("field"),
                "verification_status": "CANDIDATE" if item_clarify else "DETERMINISTIC_VERIFIED",
            })

        if not matched_items:
            clarification_fields.append("order_items")
            clarification_prompt_labels.append("order_items")
            needs_clarification = True

        # Detect quoted price conflicts (e.g., "at Rs 99999" vs INR 215.00).
        price_mismatch = False
        for ef in extraction_fields:
            if ef.get("name") == "amount" and matched_items:
                try:
                    quoted_minor = Money.from_string(str(ef.get("value", "0"))).amount_minor
                except ValueError:
                    continue
                valid_prices = set()
                sum_total_minor = 0
                for mi in matched_items:
                    p_minor = int((mi.get("price") or {}).get("amount_minor") or 0)
                    q_eff = mi.get("effective_quantity") or 0
                    valid_prices.add(p_minor)
                    if isinstance(q_eff, int) and q_eff > 0:
                        valid_prices.add(p_minor * q_eff)
                        sum_total_minor += p_minor * q_eff
                valid_prices.add(sum_total_minor)
                if quoted_minor not in valid_prices:
                    price_mismatch = True
                    clarification_fields.append("price_mismatch")
                    clarification_prompt_labels.append("price")

        inventory = [tools.call("lookup_inventory", {"sku": i["sku"]})["fact"]
                     for i in matched_items if i["sku"]]
        credit = tools.call("lookup_customer_credit", {"customer_id": customer_id or "UNKNOWN"})["fact"]
        history = tools.call("lookup_order_history", {})["history"]

        if needs_clarification or clarification_fields:
            lc_history = advance(lc_history, "CLARIFICATION_REQUIRED")
            decision = {"decision": "CLARIFICATION_REQUIRED", "rule_codes": ["SYN-AMB-01"],
                        "reasons": ["Unresolved item, quantity, price or sender identity"], "total": None}
        else:
            lc_history = advance(lc_history, "PRODUCTS_MATCHED")
            lc_history = advance(lc_history, "RULES_EVALUATED")
            decision = tools.call("evaluate_business_rules", {
                "items": matched_items, "customer": credit, "inventory": inventory,
                "credit": credit, "history": history, "allow_partial": allow_partial,
                "price_mismatch": price_mismatch})
            lc_history = advance(lc_history, "DECISION_MADE")
            lc_history = advance(lc_history, outcome_to_lifecycle_state(decision["decision"]))

        decision_value = decision["decision"]
        final_state = lc_history[-1]
        shows_commercial_values = decision_value in {"HUMAN_APPROVAL_REQUIRED", "PARTIAL_FULFILMENT", "ACCEPT"}
        primary_item = None
        if shows_commercial_values and matched_items:
            shortfall_skus = {s.get("sku") for s in (decision.get("shortfalls") or [])}
            primary_item = next(
                (i for i in matched_items if i.get("sku") not in shortfall_skus and i.get("catalogue_status") == "ACTIVE"),
                matched_items[0],
            )
        price_display = ""
        if primary_item:
            p = primary_item.get("price")
            price_display = p.get("display", "") if isinstance(p, dict) else ""
        safe_labels = list(dict.fromkeys(clarification_prompt_labels)) or ["the item name and pack size"]
        values = {"order_id": order_id,
                  "sku": primary_item["sku"] if primary_item else "",
                  "quantity": primary_item["requested_quantity"] if primary_item else 0,
                  "unit": primary_item["unit"] if primary_item else "pack",
                  "price": price_display,
                  "fields": ", ".join(safe_labels)}
        reply = tools.call("generate_customer_reply", {
            "decision": decision_value, "language": language, "values": values})

        approval = {"required": bool(decision.get("approval_required")), "approval_id": None, "status": None}
        if approval["required"]:
            approval_id = "apr-" + uuid.uuid4().hex[:10]
            canonical_preview = commercial_projection({
                "order_id": order_id, "customer_id": customer_id, "language": language,
                "decision": decision_value, "items": matched_items, "total": decision.get("total"),
            })
            rec = tools.call("request_human_approval", {
                "approval_id": approval_id, "order_id": order_id,
                "canonical_order": canonical_preview})["approval"]
            approval.update(approval_id=approval_id, status=rec["status"],
                            expires_at=rec["expires_at"], bound_order=canonical_preview,
                            authority_epoch=self.approvals.authority_epoch)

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

        audit = make_event(order_id, "agent", "process", {}, {"decision": decision_value, "lifecycle": final_state})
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
        order["claimed_language"] = claimed_language
        order["language_supported"] = language_supported
        order["provenance"] = provenance_links
        order["processing_stages"] = build_processing_stages(
            input_formats, extraction_results, self.adapter.mode.value)
        order["lifecycle"] = {"state": final_state, "history": lc_history}

        order["processing_status"] = ("PARTIALLY_EXTRACTED"
                                      if any(s != "EXTRACTED" for s in processing_statuses)
                                      else "EXTRACTED")
        order["processing_stages"].append(
            _stage(order["processing_status"], "current",
                   order["processing_status"], self.adapter.mode.value))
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
        return order
