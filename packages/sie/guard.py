"""Strict Guard verdict parsing. Only exact safe verdict passes."""
from __future__ import annotations

import re

SAFE = "Safe"
UNSAFE = "Unsafe"
CONTROVERSIAL = "Controversial"
KNOWN = {SAFE, UNSAFE, CONTROVERSIAL}


def parse_guard_content(content: str) -> dict:
    if not isinstance(content, str) or not content.strip():
        return {"verdict": None, "categories": None, "status": "malformed"}
    lines = [line.strip() for line in content.strip().splitlines() if line.strip()]
    safety = [line for line in lines if line.startswith("Safety:")]
    categories = [line for line in lines if line.startswith("Categories:")]
    refusal = [line for line in lines if line.startswith("Refusal:")]
    allowed = ("Safety:", "Categories:", "Refusal:")
    if any(not line.startswith(allowed) for line in lines):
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


def evaluate_guard_response(body: dict, model: str) -> dict:
    result = {"guard_id": "grd-" + str(body.get("id", "unknown")),
              "verdict": None, "reason": "GUARD_INVALID", "categories": [],
              "model": model, "mode": body.get("_mode", "UNKNOWN"),
              "request_id": body.get("id"), "usage": body.get("usage")}
    if not isinstance(body, dict) or body.get("_error"):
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
    elif parsed["status"] == "unknown":
        result["reason"] = "GUARD_UNKNOWN"
    elif parsed["verdict"] == SAFE and parsed["categories"] == "None":
        result["reason"] = "GUARD_SAFE"
        result["decision"] = "PASS"
        return result
    elif parsed["verdict"] == UNSAFE:
        result["reason"] = "GUARD_UNSAFE"
    elif parsed["verdict"] == CONTROVERSIAL:
        result["reason"] = "GUARD_CONTROVERSIAL"
    else:
        result["reason"] = "GUARD_MALFORMED"
    result["decision"] = "BLOCK"
    return result
