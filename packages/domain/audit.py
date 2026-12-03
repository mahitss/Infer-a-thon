"""Append-only audit event factory. Writes go through the tool gateway only."""
from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone


def make_event(order_id: str, actor: str, action: str, before: dict, after: dict) -> dict:
    def digest(value):
        return hashlib.sha256(json.dumps(value, sort_keys=True, ensure_ascii=False).encode()).hexdigest()
    return {"order_id": order_id, "actor": actor, "action": action,
            "before_hash": digest(before), "after_hash": digest(after),
            "timestamp": datetime.now(timezone.utc).isoformat()}
