"""Typed SIE capability adapters for verified multimodal contracts.

LIVE calls require explicit SIE_MODE=LIVE and a valid key. OFFLINE_TEST returns
labelled fixtures only and never produces production-authoritative results.
No model is downloaded and no live call is made by evaluation or tests.
"""
from __future__ import annotations

import base64
import json
import os
import re
import urllib.error
import urllib.request
from pathlib import Path

from .adapter import SIEAdapter
from .modes import ExecutionMode

AUDIO_MODEL = "openai/whisper-large-v3-turbo"
AUDIO_ENDPOINT = "https://api.superlinked.com/v1/audio/transcriptions"
IMAGE_MODEL = "zai-org/GLM-OCR"
IMAGE_ENDPOINT = "https://api.superlinked.com/v1/extract/" + IMAGE_MODEL.replace("/", "%2F")
DOC_MODEL = "docling"
DOC_ENDPOINT = "https://api.superlinked.com/v1/extract/docling"
ENCODE_MODEL = "BAAI/bge-m3"
ENCODE_ENDPOINT = "https://api.superlinked.com/v1/encode/" + ENCODE_MODEL.replace("/", "%2F")
SCORE_MODEL = "Qwen/Qwen3-Reranker-4B"
SCORE_ENDPOINT = "https://api.superlinked.com/v1/score/" + SCORE_MODEL.replace("/", "%2F")
TRANSLATE_MODEL = "google/madlad400-3b-mt"
CHAT_ENDPOINT = "https://api.superlinked.com/v1/chat/completions"
TIMEOUT_S = 150
MAX_AUDIO_BYTES = 16 * 1024 * 1024
MAX_IMAGE_BYTES = 16 * 1024 * 1024
MAX_PDF_BYTES = 16 * 1024 * 1024


class MultimodalSIEAdapter(SIEAdapter):
    """SIE adapter with typed transcription, vision, document and retrieval calls."""

    def _post_json(self, url: str, payload: dict) -> dict:
        key = os.environ.get("SIE_API_KEY", "")
        req = urllib.request.Request(
            url, data=json.dumps(payload).encode("utf-8"), method="POST",
            headers={"Authorization": "Bearer " + key, "Content-Type": "application/json",
                     "Accept": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=TIMEOUT_S) as resp:
                return json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            try:
                body = json.loads(exc.read().decode("utf-8"))
            except Exception:
                body = {}
            body["_error"] = True
            body["_code"] = str(exc.code)
            return body
        except Exception as exc:
            return {"_error": True, "_code": type(exc).__name__}

    def _fixture(self, capability: str) -> dict:
        return {"mode": "OFFLINE_TEST", "authoritative": False, "capability": capability,
                "note": "SIMULATED FIXTURE — not a live SIE result"}

    def transcribe_audio(self, content: bytes, filename: str = "audio.wav") -> dict:
        if self.mode != ExecutionMode.LIVE:
            return {**self._fixture("audio_transcription"), "text": None,
                    "status": "MANUAL_TRANSCRIPT_REQUIRED"}
        if len(content) > MAX_AUDIO_BYTES:
            return {"_error": True, "_code": "PAYLOAD_TOO_LARGE"}
        safe_filename = re.sub(r"[^A-Za-z0-9_.-]", "_", Path(filename or "audio.wav").name)[:120] or "audio.wav"
        boundary = "----orderdeskboundary"
        field = ("--" + boundary + "\r\n"
                 'Content-Disposition: form-data; name="model"\r\n\r\n' + AUDIO_MODEL + "\r\n"
                 "--" + boundary + "\r\n"
                 'Content-Disposition: form-data; name="file"; filename="' + safe_filename + '"\r\n'
                 "Content-Type: application/octet-stream\r\n\r\n")
        body = field.encode() + content + ("\r\n--" + boundary + "--\r\n").encode()
        req = urllib.request.Request(
            AUDIO_ENDPOINT, data=body, method="POST",
            headers={"Authorization": "Bearer " + os.environ.get("SIE_API_KEY", ""),
                     "Content-Type": "multipart/form-data; boundary=" + boundary,
                     "Accept": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=TIMEOUT_S) as resp:
                data = json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            return {"_error": True, "_code": str(exc.code)}
        except Exception as exc:
            return {"_error": True, "_code": type(exc).__name__}
        return {"mode": "LIVE_SIE", "authoritative": True, "model": AUDIO_MODEL,
                "text": data.get("text", ""), "language": data.get("language"),
                "usage": data.get("usage")}

    def understand_image(self, content: bytes, fmt: str = "jpeg") -> dict:
        if self.mode != ExecutionMode.LIVE:
            return {**self._fixture("image_understanding"), "text": None,
                    "status": "MANUAL_ENTRY_REQUIRED"}
        if len(content) > MAX_IMAGE_BYTES:
            return {"_error": True, "_code": "PAYLOAD_TOO_LARGE"}
        payload = {"items": [{"images": [{"data": base64.b64encode(content).decode("ascii"),
                                          "format": fmt}]}],
                   "params": {"instruction": "Extract all order line items, product names, quantities and units as plain text."}}
        data = self._post_json(IMAGE_ENDPOINT, payload)
        if data.get("_error"):
            return data
        item = (data.get("items") or [{}])[0]
        return {"mode": "LIVE_SIE", "authoritative": True, "model": IMAGE_MODEL,
                "text": item.get("data", {}).get("text") if isinstance(item.get("data"), dict) else str(item.get("data", "")),
                "rows": item.get("entities", []), "usage": data.get("usage")}

    def parse_document(self, content: bytes) -> dict:
        if self.mode != ExecutionMode.LIVE:
            return {**self._fixture("document_to_markdown"), "markdown": None,
                    "status": "LOCAL_PARSER_REQUIRED"}
        if len(content) > MAX_PDF_BYTES:
            return {"_error": True, "_code": "PAYLOAD_TOO_LARGE"}
        payload = {"items": [{"document": {"data": base64.b64encode(content).decode("ascii"),
                                            "format": "pdf"}}]}
        data = self._post_json(DOC_ENDPOINT, payload)
        if data.get("_error"):
            return data
        item = (data.get("items") or [{}])[0]
        d = item.get("data", {})
        return {"mode": "LIVE_SIE", "authoritative": True, "model": DOC_MODEL,
                "markdown": d.get("markdown", "") if isinstance(d, dict) else str(d),
                "usage": data.get("usage")}

    def extract_entities(self, text: str, labels: list) -> dict:
        if self.mode != ExecutionMode.LIVE:
            return {**self._fixture("structured_extraction"), "entities": []}
        url = "https://api.superlinked.com/v1/extract/urchade%2Fgliner_multi-v2.1"
        data = self._post_json(url, {"items": [{"text": text}], "params": {"labels": labels}})
        if data.get("_error"):
            return data
        item = (data.get("items") or [{}])[0]
        return {"mode": "LIVE_SIE", "authoritative": True, "model": "urchade/gliner_multi-v2.1",
                "entities": item.get("entities", []), "usage": data.get("usage")}

    def encode(self, texts: list) -> dict:
        if self.mode != ExecutionMode.LIVE:
            return {**self._fixture("embeddings"), "vectors": None}
        data = self._post_json(ENCODE_ENDPOINT, {"items": [{"text": t} for t in texts]})
        if data.get("_error"):
            return data
        return {"mode": "LIVE_SIE", "authoritative": True, "model": ENCODE_MODEL,
                "vectors": [i.get("dense") for i in data.get("items", [])],
                "usage": data.get("usage")}

    def score(self, query: str, items: list) -> dict:
        if self.mode != ExecutionMode.LIVE:
            return {**self._fixture("reranking"), "scores": None}
        payload = {"query": {"text": query}, "items": [{"id": str(i), "text": t} for i, t in enumerate(items)]}
        data = self._post_json(SCORE_ENDPOINT, payload)
        if data.get("_error"):
            return data
        return {"mode": "LIVE_SIE", "authoritative": True, "model": SCORE_MODEL,
                "scores": data.get("scores", []), "usage": data.get("usage")}

    def translate(self, text: str, target_language: str) -> dict:
        if self.mode != ExecutionMode.LIVE:
            return {**self._fixture("translation"), "text": None}
        prompt = "Translate to " + target_language + ": " + text
        data = self._post_json(CHAT_ENDPOINT, {"model": TRANSLATE_MODEL,
                                                "messages": [{"role": "user", "content": prompt}],
                                                "temperature": 0, "max_completion_tokens": 256})
        if data.get("_error"):
            return data
        return {"mode": "LIVE_SIE", "authoritative": True, "model": TRANSLATE_MODEL,
                "text": (data.get("choices") or [{}])[0].get("message", {}).get("content", ""),
                "usage": data.get("usage")}
