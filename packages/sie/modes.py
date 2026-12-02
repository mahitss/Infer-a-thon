"""Explicit SIE execution modes. No implicit downgrades are permitted."""
from __future__ import annotations

import os
from enum import Enum

LIVE_MODEL = "Qwen/Qwen3Guard-Gen-4B"
LIVE_ENDPOINT = "https://api.superlinked.com/v1/chat/completions"


class ExecutionMode(str, Enum):
    LIVE = "LIVE"
    OFFLINE_TEST = "OFFLINE_TEST"


class SIEConfigurationError(RuntimeError):
    """Raised when a requested mode cannot be safely satisfied."""


def resolve_mode() -> ExecutionMode:
    """Resolve execution mode from explicit configuration.

    LIVE requires SIE_MODE=LIVE and SIE_LIVE_ENABLED=1.
    OFFLINE_TEST requires SIE_MODE=OFFLINE_TEST (or SIE_MODE unset for local tests).
    Any other value is rejected.
    """
    raw = os.environ.get("SIE_MODE", "OFFLINE_TEST").strip().upper()
    if raw == ExecutionMode.LIVE.value:
        if os.environ.get("SIE_LIVE_ENABLED", "").strip() != "1":
            raise SIEConfigurationError("LIVE mode requires SIE_LIVE_ENABLED=1")
        return ExecutionMode.LIVE
    if raw == ExecutionMode.OFFLINE_TEST.value:
        return ExecutionMode.OFFLINE_TEST
    raise SIEConfigurationError("invalid SIE_MODE: " + raw)


def validate_live_config(api_key: str | None, model: str, endpoint: str) -> None:
    """Validate every prerequisite for a live Guard call. Never returns a verdict."""
    if not api_key or not isinstance(api_key, str) or not api_key.strip():
        raise SIEConfigurationError("LIVE mode requires a non-empty API key")
    if model != LIVE_MODEL:
        raise SIEConfigurationError("LIVE mode requires the documented Guard model")
    if endpoint != LIVE_ENDPOINT:
        raise SIEConfigurationError("LIVE mode requires the documented endpoint")
