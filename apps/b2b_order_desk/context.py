"""Runtime context wiring."""
from __future__ import annotations

import json
import os
from pathlib import Path

from packages.agent import Orchestrator
from packages.ingestion import EvidenceStore
from packages.messaging import ReceiptStore
from packages.sie import MultimodalSIEAdapter
from packages.storage import Database, ToolGateway

ROOT = Path(__file__).resolve().parents[2]
DB_PATH = Path(os.environ.get("ORDER_DESK_DB", str(ROOT / "var" / "order_desk.sqlite3")))
EVIDENCE_ROOT = Path(os.environ.get("ORDER_DESK_EVIDENCE", str(ROOT / "var" / "evidence")))
SCHEMA_PATH = ROOT / "schemas" / "order_transaction_v1.schema.json"


def build_context() -> dict:
    db = Database(DB_PATH)
    db.initialize()
    gateway = ToolGateway(db)
    store = EvidenceStore(EVIDENCE_ROOT)
    adapter = MultimodalSIEAdapter()
    schema = json.loads(SCHEMA_PATH.read_text(encoding="utf-8")) if SCHEMA_PATH.exists() else {}
    receipts = ReceiptStore(db)
    return {"db": db, "gateway": gateway, "evidence": store, "receipts": receipts,
            "auth": None,
            "orchestrator": Orchestrator(gateway, store, adapter, schema=schema,
                                         receipt_store=receipts),
            "adapter": adapter}
