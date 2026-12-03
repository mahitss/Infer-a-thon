"""Genuine local PDF text extraction for born-digital purchase orders."""
from __future__ import annotations

import re
import zlib
from pathlib import Path

from .models import ExtractionBundle, ExtractedField

MAX_BYTES = 16 * 1024 * 1024
MAX_PAGES = 20


class PdfExtractionError(ValueError):
    pass


def _streams(content: bytes):
    for match in re.finditer(rb"stream\r?\n(.*?)\r?\nendstream", content, re.DOTALL):
        data = match.group(1)
        try:
            data = zlib.decompress(data)
        except zlib.error:
            pass
        yield data


def _text_from_stream(data: bytes) -> str:
    # PDF text-showing operators: (text) Tj / [(text) ...] TJ
    chunks = re.findall(rb"\((?:\\.|[^\(\\])*\)", data)
    out = []
    for chunk in chunks:
        raw = chunk[1:-1].replace(b"\\(", b"(").replace(b"\\)", b")")
        try:
            out.append(raw.decode("utf-8"))
        except UnicodeDecodeError:
            continue
    return " ".join(out)


def extract_pdf_content(content: bytes, source_ref: str) -> ExtractionBundle:
    if not isinstance(content, bytes) or not content.startswith(b"%PDF-"):
        raise PdfExtractionError("invalid PDF signature")
    if len(content) > MAX_BYTES:
        raise PdfExtractionError("PDF exceeds size limit")
    page_count = len(re.findall(rb"/Type\s*/Page[^s]", content))
    if page_count > MAX_PAGES:
        raise PdfExtractionError("PDF exceeds page limit")
    lines = []
    for page_no, stream in enumerate(_streams(content), 1):
        text = _text_from_stream(stream)
        if text.strip():
            lines.append((page_no, text))
    if not lines:
        raise PdfExtractionError("no extractable text — likely image-based PDF")
    combined = "\n".join(text for _, text in lines)
    fields = [ExtractedField(name="document_text", value=combined, field_type="text",
                             state="EXPLICITLY_EXTRACTED", source_ref=source_ref,
                             span={"page": lines[0][0]}, extraction_method="LOCAL_PDF_TEXT").to_dict()]
    return ExtractionBundle(source_ref=source_ref, original_text=combined,
                            language="en", fields=fields, items=[],
                            processing_status="EXTRACTED",
                            extraction_method="LOCAL_PDF_TEXT",
                            notes=["page_count=" + str(page_count),
                                   "table_extraction=UNSUPPORTED",
                                   "page_provenance=" + str([p for p, _ in lines])])
