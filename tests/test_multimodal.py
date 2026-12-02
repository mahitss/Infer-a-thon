"""Multimodal extraction and security regression tests."""
import tempfile
import unittest
from pathlib import Path

from packages.agent import Orchestrator
from packages.extraction import (OfflineRows, OfflineTranscript, extract_pdf_content,
                                 extract_text_order_fields)
from packages.extraction.audio import validate_audio
from packages.extraction.image import validate_image
from packages.extraction.pdf import PdfExtractionError
from packages.ingestion import EvidenceStore
from packages.sie import ExecutionMode, MultimodalSIEAdapter
from packages.storage import Database, ToolGateway


def make_pdf(text):
    stream = ("BT /F1 12 Tf 72 720 Td (" + text + ") Tj ET").encode()
    return (b"%PDF-1.4\n1 0 obj<</Type/Catalog/Pages 2 0 R>>endobj\n"
            b"2 0 obj<</Type/Pages/Kids[3 0 R]/Count 1>>endobj\n"
            b"3 0 obj<</Type/Page/Parent 2 0 R/Contents 4 0 R>>endobj\n"
            b"4 0 obj<</Length " + str(len(stream)).encode() + b">>stream\n" + stream +
            b"\nendstream endobj\ntrailer<</Root 1 0 R>>\n%%EOF")


class TextExtractionTests(unittest.TestCase):
    def test_hindi_and_hinglish_examples(self):
        for text, lang in (("आटा 5 किलो के 10 पैकेट भेज देना।", "hi"),
                           ("Bhai 3 carton oil aur 5kg atta bhej do.", "hinglish"),
                           ("Maggi 12 wala box bhej dena.", "hinglish")):
            bundle = extract_text_order_fields(text, "ev-1")
            self.assertEqual(bundle.language, lang, text)
            self.assertEqual(bundle.original_text, text)
            self.assertTrue(bundle.items or bundle.notes)

    def test_quantity_unit_and_span_preserved(self):
        text = "2 carton sugar send tomorrow"
        bundle = extract_text_order_fields(text, "ev-2")
        names = {f["name"] for f in bundle.fields}
        self.assertIn("quantity", names)
        self.assertIn("unit", names)
        self.assertTrue(any(f["name"] == "delivery_request" for f in bundle.fields))
        self.assertTrue(all(f["source_span"]["text"] in text for f in bundle.fields))

    def test_negative_quantity_abstains(self):
        bundle = extract_text_order_fields("Maggi 12 wala box -2 carton", "ev-3")
        self.assertIn("QUANTITY_UNRESOLVED", bundle.notes)

    def test_unit_mismatch_flagged_by_item_unit(self):
        bundle = extract_text_order_fields("Maggi 12 wala box 2 litre", "ev-4")
        self.assertEqual(bundle.items[0]["unit"], "litre")


class PdfExtractionTests(unittest.TestCase):
    def test_real_text_extraction_and_page_provenance(self):
        content = make_pdf("Maggi 12 wala box 2 carton")
        bundle = extract_pdf_content(content, "ev-pdf")
        self.assertIn("Maggi 12 wala box", bundle.original_text)
        self.assertTrue(any("page" in json_span for json_span in [str(bundle.fields[0]["source_span"])]))
        self.assertIn("table_extraction=UNSUPPORTED", bundle.notes)

    def test_malformed_pdf_rejected(self):
        with self.assertRaises(PdfExtractionError):
            extract_pdf_content(b"not a pdf", "ev-bad")

    def test_image_only_pdf_rejected(self):
        content = b"%PDF-1.4\n1 0 obj<</Type/Page>>endobj\n%%EOF"
        with self.assertRaises(PdfExtractionError):
            extract_pdf_content(content, "ev-img")


class MediaValidationTests(unittest.TestCase):
    def test_audio_and_image_validation(self):
        validate_audio(b"RIFF____WAVEfmt data", "ok.wav")
        validate_image(b"\x89PNG\r\n\x1a\n", "ok.png")
        with self.assertRaises(ValueError):
            validate_audio(b"nope", "bad.mp3")
        with self.assertRaises(ValueError):
            validate_image(b"nope", "bad.jpg")

    def test_offline_fixtures_are_not_authoritative(self):
        t = OfflineTranscript("2 carton sugar", "en").to_result()
        i = OfflineRows([{"description": "sugar", "requested_quantity": 2,
                          "unit": "carton"}]).to_result()
        self.assertFalse(t.authoritative)
        self.assertFalse(i.authoritative)
        self.assertIn("OFFLINE_TEST", t.mode)
        self.assertIn("OFFLINE_TEST", i.mode)


class PipelineIntegrationTests(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        db = Database(self.tmp / "db.sqlite3"); db.initialize()
        self.gateway = ToolGateway(db)
        self.store = EvidenceStore(self.tmp / "evidence")
        self.adapter = MultimodalSIEAdapter(mode=ExecutionMode.OFFLINE_TEST)

    def _run(self, fmt, content, filename, metadata):
        asset = self.store.save(filename=filename, content=content, channel=fmt,
                                claimed_language="en", metadata=metadata)
        self.gateway.create_evidence(asset.to_dict())
        orch = Orchestrator(self.gateway, self.store, self.adapter)
        return orch.process(order_id="ord-mm", evidence_ids=[asset.evidence_id],
                            claimed_language="en", sender_ref="C-001")

    def test_pdf_end_to_end_real_extraction(self):
        order = self._run("pdf", make_pdf("Maggi 12 wala box 2 carton"), "po.pdf", {})
        self.assertEqual(order["decision"], "HUMAN_APPROVAL_REQUIRED")
        self.assertEqual(order["processing_status"], "EXTRACTED")
        self.assertIn("LOCAL_PDF_TEXT", order["extraction"]["methods"])

    def test_audio_fixture_end_to_end(self):
        meta = {"transcript": "Maggi 12 wala box 2 carton", "language": "en"}
        order = self._run("audio", b"RIFF____WAVEfmt data", "voice.wav", meta)
        self.assertEqual(order["decision"], "HUMAN_APPROVAL_REQUIRED")
        self.assertIn("OFFLINE_TEST_TRANSCRIPT", order["extraction"]["methods"])

    def test_missing_audio_transcript_abstains(self):
        order = self._run("audio", b"RIFF____WAVEfmt data", "voice.wav", {})
        self.assertEqual(order["decision"], "CLARIFICATION_REQUIRED")

    def test_guard_security_invariants_preserved(self):
        order = self._run("text", b"Maggi 12 wala box 2 carton", "order.txt", {})
        self.assertEqual(order["guard_result"]["decision"], "TEST_ONLY_PASS")
        self.assertFalse(order["guard_result"]["authoritative"])


if __name__ == "__main__":
    unittest.main()
