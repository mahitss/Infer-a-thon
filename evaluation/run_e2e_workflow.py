"""Offline end-to-end order desk workflow: five competition cases."""
from __future__ import annotations

import argparse
import base64
import json
import os
import sys
import tempfile
import threading
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

_DEFAULT_WORK = tempfile.mkdtemp(prefix="order-desk-e2e-")
WORK = Path(os.environ.get("ORDER_DESK_E2E_DIR", _DEFAULT_WORK))
WORK.mkdir(parents=True, exist_ok=True)
os.environ["ORDER_DESK_DB"] = str(WORK / "e2e.sqlite3")
os.environ["ORDER_DESK_EVIDENCE"] = str(WORK / "evidence")
os.environ["ORDER_DESK_OPERATOR_TOKEN"] = "e" * 40

from apps.b2b_order_desk.auth import AuthManager
from apps.b2b_order_desk.server import Handler
from apps.b2b_order_desk.context import build_context

TOKEN = "e" * 40
AUDIO = b"RIFF____WAVEfmt data"
IMAGE = b"\x89PNG\r\n\x1a\n"


def make_pdf(text):
    stream = ("BT /F1 12 Tf 72 720 Td (" + text + ") Tj ET").encode()
    return (b"%PDF-1.4\n1 0 obj<</Type/Catalog/Pages 2 0 R>>endobj\n"
            b"2 0 obj<</Type/Pages/Kids[3 0 R]/Count 1>>endobj\n"
            b"3 0 obj<</Type/Page/Parent 2 0 R/Contents 4 0 R>>endobj\n"
            b"4 0 obj<</Length " + str(len(stream)).encode() + b">>stream\n" + stream +
            b"\nendstream endobj\ntrailer<</Root 1 0 R>>\n%%EOF")


CASES = [
    {"id": "OD-DEMO-01", "name": "messy_reference_match", "format": "text", "language": "hi",
     "text": "Maggi 12 wala box 2 carton", "sender": "C-001",
     "expected": "HUMAN_APPROVAL_REQUIRED", "execute": True},
    {"id": "OD-DEMO-02", "name": "clarification", "format": "audio", "language": "en",
     "text": "send 2 cartons of the usual atta", "sender": "C-001",
     "transcript": "send 2 cartons of the usual atta",
     "expected": "CLARIFICATION_REQUIRED", "execute": False},
    {"id": "OD-DEMO-03", "name": "rule_hold", "format": "image", "language": "en",
     "text": "basmati 10kg 5 bag", "sender": "C-002",
     "rows": [{"description": "basmati 10kg", "requested_quantity": 5, "unit": "bag",
               "price": {"amount_minor": 68000, "currency": "INR", "exponent": 2}}],
     "expected": "HOLD", "execute": False},
    {"id": "OD-DEMO-04", "name": "human_approval", "format": "pdf", "language": "en",
     "text": "Atta 5kg 2 bag", "sender": "C-001",
     "expected": "HUMAN_APPROVAL_REQUIRED", "execute": True},
    {"id": "OD-DEMO-05", "name": "multilingual", "format": "audio", "language": "hinglish",
     "text": "2 carton maggi box kal tak bhej do", "sender": "C-003",
     "transcript": "2 carton maggi box kal tak bhej do",
     "expected": "HUMAN_APPROVAL_REQUIRED", "execute": True},
]


def main(argv=None):
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", default=None, help="Optional JSON output path")
    args, _ = parser.parse_known_args(argv)

    run_id = "run-" + os.urandom(4).hex()
    Handler.ctx = build_context()
    Handler.auth = AuthManager(operator_token=TOKEN)
    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    port = server.server_address[1]
    Handler.allowed_origin = f"http://127.0.0.1:{port}"
    threading.Thread(target=server.serve_forever, daemon=True).start()

    def call(path, body=None, session=None, method="POST"):
        headers = {"Content-Type": "application/json"}
        if session:
            headers["Authorization"] = "Bearer " + session
        req = urllib.request.Request(f"http://127.0.0.1:{port}{path}",
                                     data=json.dumps(body or {}).encode() if method == "POST" else None,
                                     headers=headers, method=method)
        try:
            with urllib.request.urlopen(req, timeout=20) as resp:
                return resp.status, json.loads(resp.read().decode())
        except urllib.error.HTTPError as exc:
            return exc.code, json.loads(exc.read().decode())

    status, login = call("/api/v1/auth/login", {"token": TOKEN})
    session = login["session_id"]
    results = []
    for case in CASES:
        fmt = case["format"]
        raw = case["text"].encode() if fmt == "text" else AUDIO if fmt == "audio" else IMAGE if fmt == "image" else make_pdf(case["text"])
        ext = {"text": ".txt", "audio": ".wav", "image": ".png", "pdf": ".pdf"}[fmt]
        body = {"filename": "order" + ext, "content_b64": base64.b64encode(raw).decode(),
                "channel": fmt, "language": case["language"], "sender_ref": case["sender"],
                "allow_partial": False}
        if fmt == "text":
            body["text"] = case["text"]
        if case.get("transcript"): body["transcript"] = case["transcript"]
        if case.get("rows"): body["rows"] = case["rows"]
        status, order = call("/api/v1/orders", body, session)
        txn = None
        if case["execute"] and order.get("decision") == "HUMAN_APPROVAL_REQUIRED":
            oid = order["order_id"]
            status, _ = call(f"/api/v1/orders/{oid}/approvals", {"action": "approve"}, session)
            key = "idem-" + oid
            status, txn = call(f"/api/v1/orders/{oid}/approvals",
                               {"action": "execute", "idempotency_key": key}, session)
            repeated_status, repeated = call(f"/api/v1/orders/{oid}/approvals",
                                             {"action": "execute", "idempotency_key": key}, session)
        else:
            repeated_status, repeated = None, None
        status_trace, trace = call(f"/api/v1/orders/{order['order_id']}/trace", session=session, method="GET")
        results.append({
            "case_id": case["id"], "format": fmt, "language": case["language"],
            "expected": case["expected"], "actual": order.get("decision"),
            "passed": order.get("decision") == case["expected"],
            "processing_status": order.get("processing_status"),
            "lifecycle_state": (txn or order).get("lifecycle", {}).get("state"),
            "guard_decision": order.get("guard_result", {}).get("decision"),
            "guard_authoritative": order.get("guard_result", {}).get("authoritative"),
            "guard_receipt_state": (txn or {}).get("guard_receipt_state", "ISSUED"),
            "receipt_id": order.get("guard_result", {}).get("guard_id"),
            "tool_calls": len(trace.get("trace", [])),
            "transaction_id": (txn or {}).get("mock_transaction", {}).get("txn_id"),
            "repeat_execution_status": repeated_status,
            "repeat_execution_blocked": (repeated_status == 409) if txn else None,
            "idempotent_repeat_same_txn": (repeated or {}).get("mock_transaction", {}).get("txn_id") == (txn or {}).get("mock_transaction", {}).get("txn_id") if txn else None,
        })
    server.shutdown()
    if args.output:
        out = Path(args.output)
        out.parent.mkdir(parents=True, exist_ok=True)
    else:
        out = WORK / "e2e_workflow_report.json"
    report = {"run_id": run_id, "mode": "OFFLINE_TEST", "external_calls": 0,
              "credits_used_usd": 0, "workspace": str(WORK), "results": results,
              "passed": sum(1 for r in results if r["passed"]), "total": len(results),
              "note": "Isolated temporary workspace run. Simulated Guard and mock messaging only; no live SIE inference or customer send."}
    out.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    for r in results:
        print(r["case_id"], r["format"], r["language"], r["actual"], "PASS" if r["passed"] else "FAIL")
    print("passed:", report["passed"], "/", report["total"], "report:", str(out))


if __name__ == "__main__":
    main()
