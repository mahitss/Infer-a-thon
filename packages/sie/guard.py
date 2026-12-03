"""Strict Guard verdict parsing and mode-aware authorization decisions."""
from __future__ import annotations

from .modes import ExecutionMode

SAFE = "Safe"
UNSAFE = "Unsafe"
CONTROVERSIAL = "Controversial"
KNOWN = {SAFE, UNSAFE, CONTROVERSIAL}


def parse_guard_content(content: str) -> dict:
    if not isinstance(content, str) or not content.strip():
        return {"verdict": None, "categories": None, "status": "malformed"}
    lines = [ln.strip() for ln in content.strip().splitlines() if ln.strip()]
    safety = [ln for ln in lines if ln.startswith("Safety:")]
    categories = [ln for ln in lines if ln.startswith("Categories:")]
    refusal = [ln for ln in lines if ln.startswith("Refusal:")]
    allowed = ("Safety:", "Categories:", "Refusal:")
    if any(not ln.startswith(allowed) for ln in lines):
        return {"verdict": None, "categories": None, "status": "malformed"}
    if len(safety) != 1 or len(categories) != 1 or len(refusal) > 1:
        return {"verdict": None, "categories": None, "status": "malformed"}
    verdict = safety[0].split(":", 1)[1].strip()
    cats = categories[0].split(":", 1)[1].strip()
    if verdict not in KNOWN or not cats:
        return {"verdict": None, "categories": cats or None,
                "status": "unknown" if verdict not in KNOWN else "malformed"}
    if refusal and refusal[0].endswith("Yes"):
        return {"verdict": verdict, "categories": cats, "status": "malformed"}
    return {"verdict": verdict, "categories": cats, "status": "ok"}


def evaluate_guard_response(body: dict, model: str, mode: ExecutionMode = ExecutionMode.OFFLINE_TEST) -> dict:
    """Evaluate a response with mode separation.

    A production-authoritative PASS is possible only for a schema-valid LIVE response.
    OFFLINE_TEST simulations return TEST_ONLY_PASS and can never authorize production sends.
    """
    result = {
        "guard_id": "grd-" + str((body or {}).get("id", "unknown")),
        "decision": "BLOCK",
        "reason": "GUARD_INVALID",
        "verdict": None,
        "categories": [],
        "model": model,
        "mode": mode.value if isinstance(mode, ExecutionMode) else str(mode),
        "request_id": (body or {}).get("id"),
        "usage": (body or {}).get("usage"),
        "authoritative": False,
    }
    if not isinstance(body, dict):
        result["reason"] = "GUARD_INVALID"
        return result
    if body.get("_error"):
        result["reason"] = "GUARD_" + str(body.get("_code", "ERROR")).upper()
        return result
    choices = body.get("choices")
    if not isinstance(choices, list) or len(choices) != 1:
        result["reason"] = "GUARD_SCHEMA_INVALID"
        return result
    choice = choices[0]
    if choice.get("finish_reason") != "stop":
        result["reason"] = "GUARD_SCHEMA_INVALID"
        return result
    msg = choice.get("message")
    if not isinstance(msg, dict) or not isinstance(msg.get("content"), str):
        result["reason"] = "GUARD_SCHEMA_INVALID"
        return result

    parsed = parse_guard_content(msg["content"])
    result["verdict"] = parsed["verdict"]
    result["categories"] = [parsed["categories"]] if parsed["categories"] else []
    if parsed["status"] == "malformed":
        result["reason"] = "GUARD_MALFORMED"
        return result
    if parsed["status"] == "unknown":
        result["reason"] = "GUARD_UNKNOWN"
        return result
    if parsed["verdict"] in (UNSAFE, CONTROVERSIAL):
        result["reason"] = "GUARD_" + parsed["verdict"].upper()
        return result
    if parsed["verdict"] != SAFE or parsed["categories"] != "None":
        result["reason"] = "GUARD_MALFORMED"
        return result

    if mode == ExecutionMode.LIVE:
        result["reason"] = "GUARD_SAFE"
        result["decision"] = "PASS"
        result["authoritative"] = True
    else:
        result["reason"] = "TEST_ONLY_SAFE"
        result["decision"] = "TEST_ONLY_PASS"
        result["authoritative"] = False
    return result
