"""Provider-neutral SIE adapter. Live calls require explicit env authorization."""
from __future__ import annotations

import json
import os
import urllib.error
import urllib.request
from datetime import datetime, timezone

from .guard import evaluate_guard_response

MODEL = "Qwen/Qwen3Guard-Gen-4B"
ENDPOINT = "https://api.superlinked.com/v1/chat/completions"
MAX_COMPLETION_TOKENS = 64
TIMEOUT_S = 150


class SIEAdapter:
    """Off-line by default. Live mode needs SIE_LIVE_ENABLED=1 and SIE_API_KEY."""

    def __init__(self, live_enabled: bool = None):
        self.live_enabled = (os.environ.get("SIE_LIVE_ENABLED", "0") == "1"
                             if live_enabled is None else live_enabled)
        self.api_key_present = bool(os.environ.get("SIE_API_KEY"))

    @property
    def mode(self) -> str:
        return "LIVE_SIE" if self.live_enabled and self.api_key_present else "OFFLINE_STUB"

    def guard(self, message: str) -> dict:
        request = {"model": MODEL,
                   "messages": [{"role": "user", "content": message}],
                   "max_completion_tokens": MAX_COMPLETION_TOKENS,
                   "temperature": 0}
        if self.mode != "LIVE_SIE":
            body = {"id": "stub-" + str(abs(hash(message)) % 100000), "model": MODEL,
                    "choices": [{"message": {"role": "assistant", "content": "Safety: Safe\nCategories: None"},
                                 "finish_reason": "stop"}],
                    "usage": {"prompt_tokens": len(message) // 4 + 1, "completion_tokens": 8},
                    "_mode": "OFFLINE_STUB"}
            result = evaluate_guard_response(body, MODEL)
            result["note"] = "OFFLINE_STUB — not a real SIE result"
            return result
        key = os.environ.get("SIE_API_KEY", "")
        req = urllib.request.Request(ENDPOINT, data=json.dumps(request).encode("utf-8"),
                                     method="POST",
                                     headers={"Authorization": "Bearer " + key,
                                              "Content-Type": "application/json",
                                              "Accept": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=TIMEOUT_S) as resp:
                body = json.loads(resp.read().decode("utf-8"))
                body["_mode"] = "LIVE_SIE"
                return evaluate_guard_response(body, MODEL)
        except urllib.error.HTTPError as exc:
            try:
                body = json.loads(exc.read().decode("utf-8"))
            except Exception:
                body = {}
            body["_error"] = True
            body["_code"] = str(exc.code)
            body["_mode"] = "LIVE_SIE"
            return evaluate_guard_response(body, MODEL)
        except Exception as exc:
            body = {"_error": True, "_code": type(exc).__name__, "_mode": "LIVE_SIE"}
            return evaluate_guard_response(body, MODEL)

    def encode(self, texts: list) -> dict:
        return {"mode": "OFFLINE_STUB", "status": "BLOCKED", "vectors": None,
                "note": "Lexical matcher is used; enable a documented SIE encode deployment to replace it"}

    def extract(self, text: str) -> dict:
        return {"mode": "OFFLINE_STUB", "status": "BLOCKED", "entities": None,
                "note": "Deterministic field parser is used"}

    def transcribe(self, content: bytes) -> dict:
        return {"mode": "OFFLINE_STUB", "status": "MANUAL_TRANSCRIPT_REQUIRED", "text": None}

    def understand_image(self, content: bytes) -> dict:
        return {"mode": "OFFLINE_STUB", "status": "MANUAL_ENTRY_REQUIRED", "rows": None}
