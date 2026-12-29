#!/usr/bin/env python3
"""Publish results/AUDIT.md (and README.md) to the Meko datapack as artifacts via artifact_put."""
from __future__ import annotations

import base64
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from agentlib.meko_client import MekoMCP  # noqa: E402
from agentlib.meko_kb import DATAPACK_ID  # noqa: E402

RESULTS = ROOT / "results"


def main() -> int:
    m = MekoMCP()
    m.initialize()
    r = m.call_tool("conversation_create", {
        "agent_id": "tokenledger:publisher", "datapack_id": DATAPACK_ID,
        "title": "TokenLedger — final audit artifact publication",
    })
    conv = r["payload"]["id"]
    record = {"conversation_id": conv, "datapack_id": DATAPACK_ID, "artifacts": []}
    for fname, path in (("TokenLedger-AUDIT.md", RESULTS / "AUDIT.md"), ("TokenLedger-README.md", ROOT / "README.md")):
        data = path.read_bytes()
        res = m.call_tool("artifact_put", {
            "filename": fname, "content_base64": base64.b64encode(data).decode(),
            "content_type": "text/markdown", "conversation_id": conv,
            "datapack_id": DATAPACK_ID, "agent_id": "tokenledger:publisher",
        })
        payload = res.get("payload") or {}
        record["artifacts"].append({"filename": fname, "size": len(data), "put_payload": payload})
        print("artifact_put", fname, json.dumps(payload, ensure_ascii=False)[:300])
    # read the audit artifact back to verify it is retrievable
    hash_ = None
    for a in record["artifacts"]:
        p = a.get("put_payload") or {}
        if a["filename"] == "TokenLedger-AUDIT.md":
            hash_ = p.get("content_hash") or p.get("hash") or (p.get("artifact") or {}).get("content_hash")
    if hash_:
        g = m.call_tool("artifact_get", {"content_hash": hash_, "conversation_id": conv,
                                         "datapack_id": DATAPACK_ID, "agent_id": "tokenledger:publisher"})
        gp = g.get("payload") or {}
        record["artifact_get_verified"] = {"content_hash": hash_, "keys": list(gp.keys()),
                                           "size_base64": len(gp.get("content_base64") or "")}
        print("artifact_get verified:", record["artifact_get_verified"])
    else:
        record["artifact_get_verified"] = None
    (RESULTS / "artifact_record.json").write_text(json.dumps(record, ensure_ascii=False, indent=2))
    m.call_tool("conversation_delete", {"conversation_id": conv, "agent_id": "tokenledger:publisher", "datapack_id": DATAPACK_ID})
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
