"""Genuine local PDF text extraction for born-digital purchase orders."""
from __future__ import annotations

import re
import zlib
from pathlib import Path

from .models import ExtractionBundle, ExtractedField

MAX_BYTES = 16 * 1024 * 1024
MAX_PAGES = 20
MAX_DECOMPRESSED_STREAM_BYTES = 1 * 1024 * 1024
MAX_TOTAL_DECOMPRESSED_BYTES = 2 * 1024 * 1024
MAX_EXPANSION_RATIO = 100
CHUNK_SIZE = 16384


class PdfExtractionError(ValueError):
    pass


def _bounded_decompress(data: bytes, remaining_budget: int) -> bytes:
    """Streaming bounded zlib decompression protecting against decompression bombs."""
    decomp = zlib.decompressobj()
    out = bytearray()
    stream_limit = min(MAX_DECOMPRESSED_STREAM_BYTES, remaining_budget)
    ratio_limit = max(65536, len(data) * MAX_EXPANSION_RATIO)
    cap = min(stream_limit, ratio_limit)
    for idx in range(0, len(data), CHUNK_SIZE):
        chunk = decomp.decompress(data[idx: idx + CHUNK_SIZE], max_length=max(1, cap - len(out) + 1))
        out.extend(chunk)
        if len(out) > cap or decomp.unconsumed_tail:
            raise PdfExtractionError("PDF stream exceeds bounded decompression limits")
    while not decomp.eof:
        tail = decomp.flush(max(1, cap - len(out) + 1))
        if not tail:
            break
        out.extend(tail)
        if len(out) > cap:
            raise PdfExtractionError("PDF stream exceeds bounded decompression limits")
    return bytes(out)


def _streams(content: bytes):
    total_inflated = 0
    for match in re.finditer(rb"stream\r?\n(.*?)\r?\nendstream", content, re.DOTALL):
        data = match.group(1)
        if len(data) >= 2 and data[0] == 0x78 and (data[0] * 256 + data[1]) % 31 == 0:
            try:
                data = _bounded_decompress(data, MAX_TOTAL_DECOMPRESSED_BYTES - total_inflated)
            except zlib.error:
                pass
        else:
            if len(data) > MAX_DECOMPRESSED_STREAM_BYTES:
                raise PdfExtractionError("PDF stream exceeds size limit")
        total_inflated += len(data)
        if total_inflated > MAX_TOTAL_DECOMPRESSED_BYTES:
            raise PdfExtractionError("total decompressed PDF content exceeds limit")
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
