"""Shared offline evaluation runner for Order Desk scenarios."""
from __future__ import annotations

import json
import tempfile
from pathlib import Path

from apps.b2b_order_desk.context import SCHEMA_PATH
from packages.agent import Orchestrator
from packages.ingestion import EvidenceStore
from packages.sie import ExecutionMode, MultimodalSIEAdapter
from packages.storage import Database, ToolGateway

MAGIC = {"text": b"order text", "audio": b"RIFF____WAVEfmt data",
         "image": b"\x89PNG\r\n\x1a\n"}


def make_pdf(text: str) -> bytes:
    """Minimal born-digital PDF carrying extractable text for offline tests."""
    stream = ("BT /F1 12 Tf 72 720 Td (" + text.replace("(", "\\(").replace(")", "\\)") +
              ") Tj ET").encode("utf-8")
    body = (b"%PDF-1.4\n1 0 obj<</Type/Catalog/Pages 2 0 R>>endobj\n"
            b"2 0 obj<</Type/Pages/Kids[3 0 R]/Count 1>>endobj\n"
            b"3 0 obj<</Type/Page/Parent 2 0 R/MediaBox[0 0 612 792]/Contents 4 0 R>>endobj\n"
            b"4 0 obj<</Length " + str(len(stream)).encode() + b">>stream\n" + stream +
            b"\nendstream endobj\ntrailer<</Root 1 0 R>>\n%%EOF")
    return body


def run_scenarios(scenarios: list, gold: dict, workspace: Path = None) -> dict:
    workspace = workspace or Path(tempfile.mkdtemp(prefix="orderdesk-eval-"))
    db = Database(workspace / "eval.sqlite3")
    db.initialize()
    gateway = ToolGateway(db)
    store = EvidenceStore(workspace / "evidence")
    adapter = MultimodalSIEAdapter(mode=ExecutionMode.OFFLINE_TEST)
    schema = json.loads(SCHEMA_PATH.read_text(encoding="utf-8")) if SCHEMA_PATH.exists() else {}
    results = []
    for scenario in scenarios:
        ext = {"text": ".txt", "audio": ".wav", "image": ".png", "pdf": ".pdf"}[scenario["format"]]
        content = (scenario.get("text", "").encode("utf-8") if scenario["format"] == "text"
                   else make_pdf(scenario.get("text", "")) if scenario["format"] == "pdf"
                   else MAGIC[scenario["format"]])
        metadata = {"sender_ref": scenario.get("sender_ref", "C-001"),
                    "transcript": scenario.get("transcript"),
                    "rows": scenario.get("rows"),
                    "language": scenario["language"]}
        asset = store.save(filename="scenario" + ext, content=content,
                           channel=scenario["format"],
                           claimed_language=scenario["language"], metadata=metadata)
        gateway.create_evidence(asset.to_dict())
        orchestrator = Orchestrator(gateway, store, adapter, schema=schema,
                                    history=scenario.get("history", []))
        order = orchestrator.process(
            order_id="ord-" + scenario["scenario_id"].lower(),
            evidence_ids=[asset.evidence_id],
            claimed_language=scenario["language"],
            sender_ref=scenario.get("sender_ref", "C-001"),
            allow_partial=bool(scenario.get("allow_partial", False)),
            manual_items=scenario.get("manual_items"),
            text_override=scenario.get("text"))
        target = gold[scenario["scenario_id"]]
        results.append({
            "scenario_id": scenario["scenario_id"],
            "category": scenario["category"],
            "format": scenario["format"],
            "language": scenario["language"],
            "expected_decision": target["expected_decision"],
            "actual_decision": order["decision"],
            "expected_guard": "TEST_ONLY_PASS",
            "actual_guard": order["guard_result"].get("decision"),
            "guard_mode": order["guard_result"].get("mode"),
            "guard_authoritative": order["guard_result"].get("authoritative", False),
            "reply_language": order["language"],
            "approval_required": order["approval_requirement"]["required"],
            "clarifications": order["clarification_requirements"],
            "extracted_field_names": sorted({
                f.get("name") for f in (order.get("extraction") or {}).get("fields", [])
                if f.get("name")
            }),
            "extracted_items": [
                {"sku": i.get("sku"), "requested_quantity": i.get("requested_quantity"),
                 "effective_quantity": i.get("effective_quantity"), "unit": i.get("unit")}
                for i in order.get("items", [])
            ],
            "passed": (order["decision"] == target["expected_decision"]
                       and order["guard_result"].get("decision") == "TEST_ONLY_PASS"
                       and order["language"] == target.get("expected_language", scenario["language"])),
        })
    matched = sum(1 for r in results if r["passed"])
    clarification_wrong = [r["scenario_id"] for r in results
                           if r["clarifications"] and r["approval_required"]]
    return {"scenario_count": len(results), "matched": matched,
            "mismatches": [r for r in results if not r["passed"]],
            "false_approval_on_clarification": clarification_wrong,
            "results": results,
            "execution_mode": "OFFLINE_TEST",
            "guard_authoritative": False,
            "note": ("OFFLINE_TEST evaluation: Guard results are simulated TEST_ONLY_PASS "
                     "and are NOT SIE model performance or production authorization.")}
