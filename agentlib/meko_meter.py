"""Quota-aware wrapper around MekoMCP: logs every call (latency, bytes) to a ledger and
refuses metered calls once the benchmark budget is reached.

Metered tools (per Meko docs): context_search, memory_search, knowledgebase_search,
memory_add, conversation_add_message (1 conversation turn; may also auto-extract memories).
Non-metered: conversation_create/delete, track_token_usage, artifact_put/get, datapack_*,
knowledgebase_upload_document / knowledgebase_document_status.
"""
from __future__ import annotations

import json
import time
from pathlib import Path

from .meko_client import MekoMCP

METERED_TOOLS = {"context_search", "memory_search", "knowledgebase_search", "memory_add",
                 "conversation_add_message"}


class BudgetExceeded(RuntimeError):
    pass


class MeteredMeko:
    def __init__(self, mcp: MekoMCP, ledger_path: Path, budget: int = 180):
        self.mcp = mcp
        self.ledger_path = ledger_path
        self.budget = budget
        self.ledger_path.parent.mkdir(parents=True, exist_ok=True)
        if self.ledger_path.exists():
            try:
                self.entries = json.loads(self.ledger_path.read_text())
            except Exception:
                self.entries = []
        else:
            self.entries = []

    def _save(self) -> None:
        self.ledger_path.write_text(json.dumps(self.entries, ensure_ascii=False, indent=1))

    def metered_count(self) -> int:
        return sum(1 for e in self.entries if e.get("tool") in METERED_TOOLS and e.get("ok"))

    def call(self, tool: str, args: dict, *, tag: dict | None = None, metered: bool | None = None) -> dict:
        is_metered = (tool in METERED_TOOLS) if metered is None else metered
        if is_metered and self.metered_count() >= self.budget:
            raise BudgetExceeded(f"Meko metered-call budget {self.budget} reached (tool={tool})")
        t0 = time.time()
        ok = True
        err = None
        try:
            res = self.mcp.call_tool(tool, args)
            if res.get("is_error"):
                ok = False
                err = str(res.get("payload"))[:300]
            return res
        except Exception as exc:  # noqa: BLE001
            ok = False
            err = f"{type(exc).__name__}: {exc}"[:300]
            raise
        finally:
            latency_ms = round((time.time() - t0) * 1000, 1)
            res_bytes = 0
            try:
                res_bytes = len(json.dumps(res.get("payload"), ensure_ascii=False).encode("utf-8")) if ok else 0
            except Exception:
                pass
            entry = {
                "ts": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
                "tool": tool,
                "metered": bool(is_metered),
                "ok": ok,
                "latency_ms": latency_ms,
                "response_bytes": res_bytes,
                "error": err,
            }
            if tag:
                entry.update(tag)
            self.entries.append(entry)
            self._save()

    def summary(self) -> dict:
        by_tool = {}
        for e in self.entries:
            k = e["tool"]
            s = by_tool.setdefault(k, {"calls": 0, "ok": 0, "metered": 0, "total_latency_ms": 0.0,
                                        "total_response_bytes": 0})
            s["calls"] += 1
            s["ok"] += 1 if e.get("ok") else 0
            s["metered"] += 1 if e.get("metered") and e.get("ok") else 0
            s["total_latency_ms"] = round(s["total_latency_ms"] + float(e.get("latency_ms") or 0), 1)
            s["total_response_bytes"] += int(e.get("response_bytes") or 0)
        return {"total_calls": len(self.entries), "metered_calls": self.metered_count(),
                "budget": self.budget, "by_tool": by_tool}
