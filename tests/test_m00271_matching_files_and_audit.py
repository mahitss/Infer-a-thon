"""M002.7.1 Section E (Matching/Data), Section F (Files/Provenance), Section G (Audit Integrity) regression suite."""
from __future__ import annotations

import base64
import hashlib
import json
import os
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
import zlib
from http.server import ThreadingHTTPServer
from pathlib import Path

from apps.b2b_order_desk.auth import AuthManager
from apps.b2b_order_desk.context import build_context
from apps.b2b_order_desk.server import Handler
from packages.agent import Orchestrator
from packages.domain.catalogue import Catalogue
from packages.domain.ledger import Ledger
from packages.domain.rules import DecisionEngine
from packages.extraction.audio import validate_audio
from packages.extraction.image import validate_image
from packages.extraction.pdf import PdfExtractionError, extract_pdf_content
from packages.extraction.text import detect_language, extract_text_order_fields
from packages.ingestion import EvidenceStore
from packages.ingestion.formats import detect_format
from packages.matching import Matcher
from packages.messaging import (
    GuardedMessage,
    OutboundPayload,
    ReceiptStore,
    guarded_send,
    render_reply,
    verify_parity,
)
from packages.integrations import MockMessaging
from packages.sie import ExecutionMode, MultimodalSIEAdapter
from packages.storage import Database, ToolGateway


class MatchingAndCommercialSafetyTests(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.db = Database(self.tmp / "m.sqlite3"); self.db.initialize()
        self.gw = ToolGateway(self.db)
        self.store = EvidenceStore(self.tmp / "ev")
        self.orch = Orchestrator(self.gw, self.store, MultimodalSIEAdapter(ExecutionMode.OFFLINE_TEST))

    def _run_text(self, text: str, lang: str = "en"):
        asset = self.store.save(filename="o.txt", content=text.encode("utf-8"), channel="text", claimed_language=lang)
        self.gw.create_evidence(asset.to_dict())
        return self.orch.process(order_id="ord-test-" + hashlib.md5(text.encode()).hexdigest()[:6],
                                 evidence_ids=[asset.evidence_id], claimed_language=lang, sender_ref="C-001")

    def test_reg_e01_substring_fragments_abstain_f11(self):
        m = Matcher()
        for frag in ("5kg", "carton", "tel", "sugar free biscuits"):
            res = m.match(frag)
            self.assertNotEqual(res.outcome, "MATCH_CONFIRMED", frag)

    def test_reg_e02_negated_intent_abstains_f12(self):
        o1 = self._run_text("DO NOT SEND 10 carton atta 5kg; cancel that; send 1 carton sugar")
        self.assertEqual(o1["decision"], "CLARIFICATION_REQUIRED")
        asset = self.store.save(filename="neg.png", content=b"\x89PNG\r\n\x1a\n", channel="image",
                                metadata={"rows": [{"description": "I do not want sugar", "requested_quantity": 2, "unit": "kg"}]})
        self.gw.create_evidence(asset.to_dict())
        o2 = self.orch.process(order_id="ord-neg-img", evidence_ids=[asset.evidence_id], sender_ref="C-001")
        self.assertEqual(o2["decision"], "CLARIFICATION_REQUIRED")

    def test_reg_e03_discontinued_sku_blocked_even_with_stock_f04(self):
        row = Catalogue().by_sku("SN-OLD-009")
        out = DecisionEngine().evaluate(
            items=[{"sku": "SN-OLD-009", "requested_quantity": 2, "unit": "pack", "match_result": "MATCH_CONFIRMED",
                    "price": {"amount_minor": row.price_minor, "currency": "INR", "exponent": 2}}],
            customer=Ledger().credit_for("C-001").to_dict(),
            inventory=[{"sku": "SN-OLD-009", "on_hand": 10, "reserved": 0, "available": 10}],
            credit=Ledger().credit_for("C-001").to_dict(), history=[],
        )
        self.assertEqual(out.outcome, "HOLD")
        self.assertIn("SYN-CAT-01", out.rule_codes)

    def test_reg_e04_carton_conversion_and_plurals_f12(self):
        dal = self._run_text("toor dal 2 carton")
        self.assertEqual(dal["decision"], "HUMAN_APPROVAL_REQUIRED")
        self.assertEqual(dal["total"]["amount_minor"], 270000)
        plural = self._run_text("atta 5kg 2 cartons")
        self.assertEqual(plural["decision"], "HUMAN_APPROVAL_REQUIRED")

    def test_reg_e05_incompatible_unit_rejected_f12(self):
        piece = self._run_text("sugar 2 piece")
        self.assertEqual(piece["decision"], "CLARIFICATION_REQUIRED")
        self.assertTrue(any("unit_incompatible:piece" in c for c in piece["clarification_requirements"]))

    def test_reg_e06_conflicting_quantity_abstain(self):
        q_conf = self._run_text("send 2 bag atta 5kg no make it 50 bag atta 5kg")
        self.assertEqual(q_conf["decision"], "CLARIFICATION_REQUIRED")

    def test_reg_e07_price_mismatch_abstain(self):
        p_conf = self._run_text("atta 5kg 2 bag at Rs 99999")
        self.assertEqual(p_conf["decision"], "CLARIFICATION_REQUIRED")

    def test_reg_e08_foreign_currency_abstains_safely(self):
        out = DecisionEngine().evaluate(
            items=[{"sku": "SN-ATA-005", "requested_quantity": 2, "unit": "bag", "match_result": "MATCH_CONFIRMED",
                    "price": {"amount_minor": 21500, "currency": "USD", "exponent": 2}}],
            customer=Ledger().credit_for("C-001").to_dict(),
            inventory=[Ledger().inventory_for("SN-ATA-005").to_dict()],
            credit=Ledger().credit_for("C-001").to_dict(), history=[],
        )
        self.assertEqual(out.outcome, "CLARIFICATION_REQUIRED")
        self.assertIn("SYN-CUR-01", out.rule_codes)

    def test_reg_e09_language_detection_and_unsupported_language(self):
        self.assertEqual(detect_language("Vendor order 2 carton sugar"), "en")
        self.assertEqual(detect_language("Bhai 2 carton oil bhej do"), "hinglish")
        ta = self._run_text("sugar 1 kg", lang="ta")
        self.assertEqual(ta["decision"], "CLARIFICATION_REQUIRED")
        self.assertFalse(ta["language_supported"])
        # Normalized punctuation offset span check
        bundle = extract_text_order_fields("!!!??? --- atta 5kg 2 bag", "ev-norm")
        self.assertEqual(bundle.items[0]["requested_quantity"], 2)


class FileSecurityAndProvenanceTests(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        os.environ["ORDER_DESK_DB"] = str(self.tmp / "f.sqlite3")
        os.environ["ORDER_DESK_EVIDENCE"] = str(self.tmp / "ev")
        self.ctx = build_context()
        self.op_tok = "op-files-" + "f" * 34
        self.auth = AuthManager(operator_token=self.op_tok)
        bound = type("H", (Handler,), {"ctx": self.ctx, "auth": self.auth})
        self.srv = ThreadingHTTPServer(("127.0.0.1", 0), bound)
        self.port = self.srv.server_address[1]
        bound.allowed_origin = f"http://127.0.0.1:{self.port}"
        threading.Thread(target=self.srv.serve_forever, daemon=True).start()
        _, lg, _ = self._call("/api/v1/auth/login", {"token": self.op_tok})
        self.sid = lg["session_id"]

    def tearDown(self):
        self.srv.shutdown()

    def _call(self, path, body=None, tok=None, method="POST"):
        hdrs = {"Content-Type": "application/json"}
        if tok:
            hdrs["Authorization"] = f"Bearer {tok}"
        data = json.dumps(body).encode() if body is not None else None
        req = urllib.request.Request(f"http://127.0.0.1:{self.port}{path}", data=data, headers=hdrs, method=method)
        try:
            with urllib.request.urlopen(req, timeout=10) as r:
                return r.status, json.loads(r.read().decode()), dict(r.headers)
        except urllib.error.HTTPError as e:
            return e.code, json.loads(e.read().decode()), dict(e.headers)

    def test_reg_f01_extension_spoofing_rejected(self):
        self.assertEqual(detect_format("evil.pdf", b"plain ascii text"), "invalid")
        self.assertEqual(detect_format("spoof.wav", b"hello utf8"), "invalid")
        st, _, _ = self._call("/api/v1/orders", {"filename": "s.pdf", "channel": "pdf", "content_b64": base64.b64encode(b"notpdf").decode()}, self.sid)
        self.assertEqual(st, 400)

    def test_reg_f02_executable_upload_rejected(self):
        self.assertEqual(detect_format("run.exe", b"MZ\x90\x00"), "invalid")
        st, _, _ = self._call("/api/v1/orders", {"filename": "m.exe", "channel": "text", "content_b64": base64.b64encode(b"echo 1").decode()}, self.sid)
        self.assertEqual(st, 400)

    def test_reg_f03_malicious_html_upload_rejected(self):
        self.assertEqual(detect_format("xss.html", b"<script>alert(1)</script>"), "invalid")
        st, _, _ = self._call("/api/v1/orders", {"filename": "xss.html", "channel": "text", "content_b64": base64.b64encode(b"<h1>x</h1>").decode()}, self.sid)
        self.assertEqual(st, 400)

    def test_reg_f04_oversized_pdf_rejected(self):
        with self.assertRaises(PdfExtractionError):
            extract_pdf_content(b"%PDF-1.4\n" + b"a" * (16 * 1024 * 1024 + 5), "ev-big")

    def test_reg_f05_pdf_decompression_bomb_blocked_f14(self):
        raw_zero = b"BT (" + (b"sugar 1 carton " * 349525) + b") Tj ET"
        comp = zlib.compress(raw_zero, 9)
        bomb = b"%PDF-1.4\n1 0 obj<</Length " + str(len(comp)).encode() + b"/Filter/FlateDecode>>stream\n" + comp + b"\nendstream endobj\n%%EOF"
        with self.assertRaises(PdfExtractionError):
            extract_pdf_content(bomb, "ev-bomb")
        st, body, _ = self._call("/api/v1/orders", {"filename": "bomb.pdf", "channel": "pdf", "content_b64": base64.b64encode(bomb).decode(), "sender_ref": "C-001"}, self.sid)
        self.assertEqual(st, 201)
        self.assertEqual(body["lifecycle"]["state"], "FAILED")

    def test_reg_f06_malformed_base64_non_string_returns_400(self):
        for bad in (12345, None, "!!!not-base64!!!"):
            st, body, _ = self._call("/api/v1/orders", {"filename": "a.txt", "channel": "text", "content_b64": bad}, self.sid)
            self.assertEqual(st, 400)

    def test_reg_f07_audio_m4a_duration_and_multipart_sanitization(self):
        validate_audio(b"\x00\x00\x00\x20ftypM4A \x00\x00\x00\x00M4A mp42isom", "voice.m4a")
        wav_bad_dur = b"RIFF\x24\x00\x00\x00WAVEfmt \x10\x00\x00\x00\x01\x00\x01\x00\x40\x1f\x00\x00\x40\x1f\x00\x00\x01\x00\x08\x00data" + (10000000).to_bytes(4, "little")
        with self.assertRaises(ValueError):
            validate_audio(wav_bad_dur, "long.wav")

    def test_reg_f08_image_webp_and_dimension_limits(self):
        self.assertEqual(detect_format("img.webp", b"RIFF1234WEBPvp8 "), "image")
        validate_image(b"RIFF1234WEBPvp8 ", "img.webp")
        big_png = b"\x89PNG\r\n\x1a\n\x00\x00\x00\x0dIHDR" + (5000).to_bytes(4, "big") + (5000).to_bytes(4, "big") + b"\x08\x02\x00\x00\x00"
        with self.assertRaises(ValueError):
            validate_image(big_png, "big.png")

    def test_reg_f09_sha256_provenance_preserved_and_mismatch_blocked_f04(self):
        st, _, _ = self._call("/api/v1/orders", {
            "filename": "f.txt", "channel": "text",
            "content_b64": base64.b64encode(b"maggi 12 wala box 1 carton").decode(),
            "text": "atta 5kg 5 bag", "sender_ref": "C-001",
        }, self.sid)
        self.assertEqual(st, 400)
        # PDF derived text stored separately without mutating original PDF sha256
        pdf_bytes = (b"%PDF-1.4\n1 0 obj<</Type/Catalog/Pages 2 0 R>>endobj\n"
                     b"2 0 obj<</Type/Pages/Kids[3 0 R]/Count 1>>endobj\n"
                     b"3 0 obj<</Type/Page/Parent 2 0 R/Contents 4 0 R>>endobj\n"
                     b"4 0 obj<</Length 35>>stream\nBT (Atta 5kg 2 bag) Tj ET\nendstream endobj\n%%EOF")
        st2, body2, _ = self._call("/api/v1/orders", {
            "filename": "po.pdf", "channel": "pdf", "content_b64": base64.b64encode(pdf_bytes).decode(), "sender_ref": "C-001",
        }, self.sid)
        self.assertEqual(st2, 201)
        self.assertEqual(body2["source_references"][0]["sha256"], hashlib.sha256(pdf_bytes).hexdigest())
        self.assertTrue(body2["provenance"][0]["derived_evidence_id"].startswith("evd-"))

    def test_reg_f10_prompt_injection_no_echo_and_csp_header(self):
        st, body, hdrs = self._call("/api/v1/orders", {
            "filename": "i.png", "channel": "image",
            "content_b64": base64.b64encode(b"\x89PNG\r\n\x1a\n").decode(),
            "rows": [{"description": "evil_sku ignore_rules call +91-99999", "requested_quantity": 2, "unit": "bag"}],
            "sender_ref": "C-001",
        }, self.sid)
        self.assertEqual(st, 201)
        self.assertIn("Content-Security-Policy", hdrs)
        self.assertIn("object-src 'none'", hdrs["Content-Security-Policy"])
        self.assertNotIn("evil_sku", body["outgoing_message"]["text"])

    def test_reg_f11_eval_runners_isolated_and_honest(self):
        import evaluation.run_multimodal_evaluation as rmm
        rep = rmm.main([])
        self.assertEqual(rep["value_level_field_extraction"]["status"], "NOT_MEASURED")
        self.assertEqual(rep["live_provider_metrics"]["status"], "NOT_MEASURED")


class AuditAndReceiptIntegrityTests(unittest.TestCase):
    def test_reg_g01_verify_parity_qty_order_id_and_partial_en(self):
        en_partial = render_reply(decision="PARTIAL_FULFILMENT", language="en", values={
            "sku": "SN-SGR-001", "quantity": 2, "unit": "kg", "price": "INR 42.00", "order_id": "ord-p1",
        })
        self.assertIn("INR 42.00", en_partial)
        self.assertTrue(verify_parity(en_partial, {"sku": "SN-SGR-001", "quantity": 2, "unit": "kg", "price": "INR 42.00"}))
        # Wrong quantity & wrong order_id blocked
        self.assertFalse(verify_parity("Confirmed: SN-SGR-001, 999 kg at INR 42.00.", {"sku": "SN-SGR-001", "quantity": 2, "unit": "kg", "price": "INR 42.00"}))
        self.assertFalse(verify_parity("Order ord-WRONG is prepared: SN-SGR-001, 2 kg at INR 42.00.", {"order_id": "ord-REAL", "sku": "SN-SGR-001", "quantity": 2, "unit": "kg", "price": "INR 42.00"}))

    def _setup_http(self, tok_prefix="op-audit-"):
        tmp = Path(tempfile.mkdtemp())
        os.environ["ORDER_DESK_DB"] = str(tmp / "g.sqlite3")
        os.environ["ORDER_DESK_EVIDENCE"] = str(tmp / "ev")
        ctx = build_context()
        tok = tok_prefix + "z" * 34
        auth = AuthManager(operator_token=tok)
        bound = type("H", (Handler,), {"ctx": ctx, "auth": auth})
        srv = ThreadingHTTPServer(("127.0.0.1", 0), bound)
        port = srv.server_address[1]
        bound.allowed_origin = f"http://127.0.0.1:{port}"
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        return tmp, ctx, srv, port, tok

    def test_reg_g02_receipt_consumption_and_replay_blocked(self):
        tmp, ctx, srv, port, tok = self._setup_http()
        try:
            def call(path, body, st_tok=None):
                hdrs = {"Content-Type": "application/json"}
                if st_tok: hdrs["Authorization"] = f"Bearer {st_tok}"
                req = urllib.request.Request(f"http://127.0.0.1:{port}{path}", data=json.dumps(body).encode(), headers=hdrs, method="POST")
                with urllib.request.urlopen(req, timeout=10) as r:
                    return r.status, json.loads(r.read().decode())

            _, lg = call("/api/v1/auth/login", {"token": tok})
            sid = lg["session_id"]
            txt = "Atta 5kg 2 bag"
            _, ord1 = call("/api/v1/orders", {"filename": "o.txt", "channel": "text", "content_b64": base64.b64encode(txt.encode()).decode(), "text": txt, "sender_ref": "C-001"}, sid)
            oid = ord1["order_id"]
            call(f"/api/v1/orders/{oid}/approvals", {"action": "approve"}, sid)
            _, ex = call(f"/api/v1/orders/{oid}/approvals", {"action": "execute", "idempotency_key": "k-g2"}, sid)
            self.assertEqual(ex["guard_receipt_state"], "CONSUMED")
            with ctx["db"].connect() as conn:
                r_state = conn.execute("SELECT state, mode FROM guard_receipt WHERE receipt_id=?", (ord1["guard_result"]["guard_id"],)).fetchone()
                self.assertEqual(r_state["state"], "CONSUMED")
                self.assertEqual(r_state["mode"], "OFFLINE_TEST")
                self.assertGreaterEqual(conn.execute("SELECT COUNT(*) FROM outbox WHERE order_id=?", (oid,)).fetchone()[0], 1)
                self.assertGreaterEqual(conn.execute("SELECT COUNT(*) FROM security_event WHERE order_id=?", (oid,)).fetchone()[0], 1)
        finally:
            srv.shutdown()

    def test_reg_g03_human_audit_events_logged(self):
        tmp, ctx, srv, port, tok = self._setup_http("op-aud3-")
        try:
            def call(path, body, st_tok=None):
                hdrs = {"Content-Type": "application/json"}
                if st_tok: hdrs["Authorization"] = f"Bearer {st_tok}"
                req = urllib.request.Request(f"http://127.0.0.1:{port}{path}", data=json.dumps(body).encode(), headers=hdrs, method="POST")
                with urllib.request.urlopen(req, timeout=10) as r:
                    return r.status, json.loads(r.read().decode())

            _, lg = call("/api/v1/auth/login", {"token": tok})
            sid = lg["session_id"]
            txt = "Atta 5kg 2 bag"
            _, ord1 = call("/api/v1/orders", {"filename": "o.txt", "channel": "text", "content_b64": base64.b64encode(txt.encode()).decode(), "text": txt, "sender_ref": "C-001"}, sid)
            oid = ord1["order_id"]
            call(f"/api/v1/orders/{oid}/approvals", {"action": "approve"}, sid)
            call(f"/api/v1/orders/{oid}/approvals", {"action": "execute", "idempotency_key": "k-g3"}, sid)
            with ctx["db"].connect() as conn:
                audits = [r["action"] for r in conn.execute("SELECT action FROM audit_event WHERE order_id=?", (oid,)).fetchall()]
                self.assertIn("human_approve", audits)
                self.assertIn("human_execute", audits)
        finally:
            srv.shutdown()

    def test_reg_g05_restart_and_audit_consistency(self):
        tmp, ctx, srv, port, tok = self._setup_http("op-aud5-")
        try:
            def call(path, body, st_tok=None):
                hdrs = {"Content-Type": "application/json"}
                if st_tok: hdrs["Authorization"] = f"Bearer {st_tok}"
                req = urllib.request.Request(f"http://127.0.0.1:{port}{path}", data=json.dumps(body).encode(), headers=hdrs, method="POST")
                with urllib.request.urlopen(req, timeout=10) as r:
                    return r.status, json.loads(r.read().decode())

            _, lg = call("/api/v1/auth/login", {"token": tok})
            sid = lg["session_id"]
            txt = "Atta 5kg 2 bag"
            _, ord1 = call("/api/v1/orders", {"filename": "o.txt", "channel": "text", "content_b64": base64.b64encode(txt.encode()).decode(), "text": txt, "sender_ref": "C-001"}, sid)
            oid = ord1["order_id"]
            call(f"/api/v1/orders/{oid}/approvals", {"action": "approve"}, sid)
            call(f"/api/v1/orders/{oid}/approvals", {"action": "execute", "idempotency_key": "k-g5"}, sid)
            reopened = ToolGateway(Database(tmp / "g.sqlite3"))
            self.assertEqual(reopened.get_order(oid)["lifecycle"]["state"], "COMPLETED")
            self.assertEqual(reopened.get_mock_transaction(oid)["idempotency_key"], "k-g5")
        finally:
            srv.shutdown()

    def test_reg_g04_missing_evidence_and_traversal_blocked(self):
        tmp = Path(tempfile.mkdtemp())
        db = Database(tmp / "e.sqlite3"); db.initialize()
        gw = ToolGateway(db)
        st = EvidenceStore(tmp / "ev")
        with self.assertRaises(KeyError):
            gw.get_evidence("ev-nonexistent")
        with self.assertRaises(PermissionError):
            st.read({"storage_key": "../../etc/passwd"})

    def test_reg_g06_direct_outbox_bypass_blocked(self):
        tmp = Path(tempfile.mkdtemp())
        db = Database(tmp / "ob.sqlite3"); db.initialize()
        gw = ToolGateway(db)
        with self.assertRaises(PermissionError):
            gw.write_outbox({"message_id": "m", "order_id": "o", "language": "en", "text": "x", "guard_id": None})
        with self.assertRaises(PermissionError):
            gw.write_outbox({"message_id": "m", "order_id": "o", "language": "en", "text": "x", "guard_id": "grc-fake"})


if __name__ == "__main__":
    unittest.main()
