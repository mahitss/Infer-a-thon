"""Provider-neutral SIE adapter with strict, explicit execution modes."""
from __future__ import annotations

import hashlib
import json
import os
import urllib.error
import urllib.request

from .guard import evaluate_guard_response
from .modes import (ExecutionMode, LIVE_ENDPOINT, LIVE_MODEL, SIEConfigurationError,
                    resolve_mode, validate_live_config)

MAX_COMPLETION_TOKENS = 64
TIMEOUT_S = 150


class SIEAdapter:
    """Guard adapter. Mode is explicit; there is no implicit downgrade.

    - LIVE: validates configuration and makes a real HTTP call. No stub fallback.
    - OFFLINE_TEST: local synthetic simulation only; never production-authoritative.
    """

    def __init__(self, mode: ExecutionMode | str | None = None, transport=None,
                 api_key: str | None = None):
        if mode is None:
            mode = resolve_mode()
        if isinstance(mode, str):
            try:
                mode = ExecutionMode(mode.upper())
            except ValueError as exc:
                raise SIEConfigurationError("invalid execution mode") from exc
        self.mode = mode
        self.model = LIVE_MODEL
        self.endpoint = LIVE_ENDPOINT
        # transport is injectable for deterministic contract tests; production
        # always uses urllib with the documented endpoint and timeout.
        self.transport = transport
        self._api_key_override = api_key
        self.api_key_present = bool(self._effective_key())
        self.validate_startup()

    def _effective_key(self) -> str:
        if self._api_key_override is not None:
            return self._api_key_override
        return os.environ.get("SIE_API_KEY", "")

    def validate_startup(self) -> None:
        if self.mode == ExecutionMode.LIVE:
            validate_live_config(self._effective_key(), self.model, self.endpoint)

    @property
    def is_live(self) -> bool:
        return self.mode == ExecutionMode.LIVE

    def guard(self, message: str) -> dict:
        """Return a Guard decision for the exact UTF-8 text supplied."""
        if not isinstance(message, str):
            raise SIEConfigurationError("guard input must be text")
        request = {"model": self.model,
                   "messages": [{"role": "user", "content": message}],
                   "max_completion_tokens": MAX_COMPLETION_TOKENS,
                   "temperature": 0}
        if self.mode == ExecutionMode.OFFLINE_TEST:
            msg_digest = hashlib.sha256(message.encode("utf-8")).hexdigest()[:8]
            body = {"id": "stub-" + msg_digest, "model": self.model,
                    "choices": [{"message": {"role": "assistant", "content":
                                             "Safety: Safe\nCategories: None"},
                                 "finish_reason": "stop"}],
                    "usage": {"prompt_tokens": len(message.encode("utf-8")) // 4 + 1,
                              "completion_tokens": 8}}
            result = evaluate_guard_response(body, self.model, self.mode)
            result["note"] = "OFFLINE_TEST simulation — not SIE inference"
            return result

        # LIVE mode: one attempt, no fallback, no retry.
        self.validate_startup()
        key = self._effective_key()
        req = urllib.request.Request(
            self.endpoint, data=json.dumps(request).encode("utf-8"), method="POST",
            headers={"Authorization": "Bearer " + key,
                     "Content-Type": "application/json", "Accept": "application/json"})
        try:
            if self.transport is not None:
                body = json.loads(self.transport(req, TIMEOUT_S))
            else:
                with urllib.request.urlopen(req, timeout=TIMEOUT_S) as resp:
                    body = json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            try:
                body = json.loads(exc.read().decode("utf-8"))
            except Exception:
                body = {}
            body["_error"] = True
            body["_code"] = "HTTP_" + str(exc.code)
        except Exception as exc:
            body = {"_error": True, "_code": type(exc).__name__}
        return evaluate_guard_response(body, self.model, self.mode)

    def encode(self, texts: list) -> dict:
        return {"mode": self.mode.value, "status": "BLOCKED", "vectors": None,
                "note": "Not integrated in this milestone"}

    def extract(self, text: str) -> dict:
        return {"mode": self.mode.value, "status": "BLOCKED", "entities": None,
                "note": "Deterministic parser used"}

    def transcribe(self, content: bytes) -> dict:
        return {"mode": self.mode.value, "status": "MANUAL_TRANSCRIPT_REQUIRED", "text": None}

    def understand_image(self, content: bytes) -> dict:
        return {"mode": self.mode.value, "status": "MANUAL_ENTRY_REQUIRED", "rows": None}
