#!/usr/bin/env python3
"""TokenLedger benchmark runner — real 3-agent pipeline, Baseline vs Meko-backed.

Usage:
  python3 run_benchmark.py --mode dry                      # offline self-check, no network
  python3 run_benchmark.py --mode live --stage main --max-seconds 240
  python3 run_benchmark.py --mode live --stage scale_2x --max-seconds 240   # after pack2 upload
  python3 run_benchmark.py --mode live --stage scale_3x --max-seconds 240   # after pack3 upload

Design:
  * Every unit is one (stage, scale, arm, task) run of the 3-agent pipeline (Scout → Verifier →
    Synthesizer) and is cached per agent step under results/state/ so a run can resume after the
    shell's per-command time limit.
  * Baseline arm: every agent turn receives the FULL corpus and the FULL prior agent history.
  * Meko arm: every agent turn receives only the top-ranked chunks returned by Meko
    context_search (merged from 2 focused queries for Scout and Verifier, 1 for Synthesizer) plus
    the top memory hits from Meko memory_search for Verifier/Synthesizer. Each agent step is
    nested under its own Meko conversation (conversation_create + conversation_id), token usage is
    reported with track_token_usage, findings are written with memory_add to shared team memory,
    and the final Synthesizer turn is recorded with conversation_add_message.
  * Same runner model, temperature 0.0 for both arms. Exact provider-reported token usage logged.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

from agentlib import llm, prompts, corpus  # noqa: E402
from agentlib.meko_client import MekoMCP  # noqa: E402
from agentlib.meko_meter import MeteredMeko  # noqa: E402

DATAPACK_ID = os.environ.get("MEKO_DATAPACK_ID", "8d0890af-b5c2-4fde-939e-8502f475dd1b")
RESULTS = ROOT / "results"
TRACES = RESULTS / "traces"
STATE = RESULTS / "state"
LEDGER = RESULTS / "meko_ledger.json"
TASKS_JSON = json.loads((ROOT / "tasks" / "tasks.json").read_text())
TASKS = TASKS_JSON["tasks"]
TASK_BY_ID = {t["id"]: t for t in TASKS}

SCALE_TASKS = ["T07", "T08"]
MEKO_BUDGET = 250  # v1 used 173; v2 rerun of T06/T09/T10 stays well below 250 (free allowance: 1,000)
TOP_K = 8
PER_DOC_CAP = 3

# v2 entity-split retrieval budget (same chunk budget whatever the number of entities; the
# per-entity round-robin gives every vendor in a multi-vendor question its own chunks).
TOP_K_V2 = 12
PER_DOC_CAP_V2 = 6
GLOBAL_QUOTA_V2 = ((corpus.POLICY_DOC, 2), (corpus.CHANGELOG_DOC, 1))

# Generic query aspects (same wording for every entity; not tied to any task's answer).
ELIGIBILITY_ASPECT = "free tier signup verification credit card SMS KYC region availability Singapore commercial use"
PRICING_ASPECT = ("free tier trial pricing after the trial monthly price plan cost quota limits specifications "
                  "trial credit days cancellation auto-conversion deadline billing auto-recharge hard cap "
                  "overage December 2026 changelog update")
VERIFIER_ASPECT = ("free tier signup verification credit card SMS KYC region availability Singapore commercial use "
                   "trial pricing after the trial monthly price plan cost billing limits cancellation "
                   "auto-conversion deadline hard cap December 2026 changelog update")
SYNTH_ASPECT = ("final answer policy hard rules blocker codes trial pricing after the trial monthly price plan "
                "cancellation auto-conversion deadline December 2026 changelog citations")

# Service names used to compose retrieval queries (one or several services per task).
SERVICES = {
    "T01": "Nimbus Cloud",
    "T02": "Aether LLM API",
    "T03": "Fathom Audio",
    "T04": "CloudSprint",
    "T05": "Orbital GPU",
    "T06": "Vanta Compute",
    "T07": "Prisa Analytics",
    "T08": "BountyBoard",
    "T09": "Fathom Audio, Honeydew Data, Kite Messaging",
    "T10": "Aether LLM API, Quartz Vector, Northstar Sandbox",
}

AGENT_IDS = {"scout": "tokenledger:scout", "verifier": "tokenledger:verifier",
             "synthesizer": "tokenledger:synthesizer"}
MEMORY_AGENT_ID = "tokenledger:team"


# ---------------------------------------------------------------------------
# helpers
# ---------------------------------------------------------------------------
def est_tokens(text: str) -> int:
    return max(1, round(len(text) / 4))


def sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def state_path(unit: str, role: str, retrieval_version: str = "v1") -> Path:
    suffix = "" if retrieval_version == "v1" else f"__{retrieval_version}"
    return STATE / f"{unit.replace(':', '__')}__{role}{suffix}.json"


def load_json(path: Path):
    return json.loads(path.read_text()) if path.exists() else None


def save_json(path: Path, obj) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, ensure_ascii=False, indent=2))


def trace_path(unit: str) -> Path:
    # unit format: stage:scale:arm:task  -> results/traces/{stage}__{scale}__{arm}__{task}.json
    stage, scale, arm, task_id = unit.split(":")
    return TRACES / f"{stage}__{scale}__{arm}__{task_id}.json"


# ---------------------------------------------------------------------------
# LLM step with JSON parse + one repair attempt
# ---------------------------------------------------------------------------
MAX_TOKENS = {"scout": 1100, "verifier": 2000, "synth": 1600}


def run_llm_step(role: str, system: str, user: str) -> dict:
    msgs = [{"role": "system", "content": system}, {"role": "user", "content": user}]
    max_tok = MAX_TOKENS[role]
    res = llm.call_llm(llm.RUNNER_PLAN, msgs, max_tokens=max_tok, temperature=0.0, timeout=150.0)
    if not res.get("ok"):
        raise RuntimeError(f"runner LLM failed for {role}: {res.get('attempts')}")
    calls = [res]
    parsed = llm.extract_json(res.get("text") or "")
    repairs = 0
    if parsed is None:
        repairs += 1
        msgs2 = msgs + [
            {"role": "assistant", "content": (res.get("text") or "")[:3000]},
            {"role": "user", "content": "Your reply was not valid JSON. Reply again with ONLY the JSON object matching the schema — no markdown fences, no commentary."},
        ]
        res2 = llm.call_llm(llm.RUNNER_PLAN, msgs2, max_tokens=max_tok, temperature=0.0, timeout=150.0)
        if res2.get("ok"):
            calls.append(res2)
            parsed = llm.extract_json(res2.get("text") or "")
    return {
        "role": role,
        "llm_calls": len(calls),
        "repairs": repairs,
        "input_tokens": sum(int(c.get("input_tokens") or 0) for c in calls),
        "output_tokens": sum(int(c.get("output_tokens") or 0) for c in calls),
        "total_tokens": sum(int(c.get("total_tokens") or 0) for c in calls),
        "latency_ms": round(sum(float(c.get("latency_ms") or 0) for c in calls), 1),
        "provider": calls[-1].get("provider"),
        "model": calls[-1].get("model"),
        "providers_used": [c.get("provider") for c in calls],
        "reasoning_chars": sum(int(c.get("reasoning_chars") or 0) for c in calls),
        "parse_ok": parsed is not None,
        "parsed": parsed,
        "raw_text": (calls[-1].get("text") or "")[:6000],
        "prompt_chars": len(system) + len(user),
        "prompt_tokens_est": est_tokens(system + user),
        "attempts": [a for c in calls for a in (c.get("attempts") or [])],
    }


# ---------------------------------------------------------------------------
# Baseline arm unit
# ---------------------------------------------------------------------------
def run_baseline_unit(unit: str, task: dict, scale: str) -> dict:
    docs = corpus.docs_for_scale(scale)
    cblock = corpus.corpus_block(docs)
    corpus_sha = sha256_text(cblock)

    def get_step(role: str, builder):
        p = state_path(unit, role)
        cached = load_json(p)
        if cached:
            return cached
        user = builder()
        sys_prompt = {"scout": prompts.SCOUT_SYS, "verifier": prompts.VERIFIER_SYS,
                      "synth": prompts.SYNTH_SYS}[role]
        step = run_llm_step(role, sys_prompt, user)
        step["user_prompt_chars"] = len(user)
        save_json(p, step)
        return step

    scout = get_step("scout", lambda: prompts.baseline_scout(task, cblock))
    scout_text = scout.get("raw_text") or json.dumps(scout.get("parsed"))
    verifier = get_step("verifier", lambda: prompts.baseline_verifier(task, scout_text, cblock))
    verifier_text = verifier.get("raw_text") or json.dumps(verifier.get("parsed"))
    synth = get_step("synth", lambda: prompts.baseline_synth(task, scout_text, verifier_text, cblock))

    steps = [scout, verifier, synth]
    trace = {
        "unit": unit, "task_id": task["id"], "arm": "baseline", "scale": scale,
        "corpus_docs": len(docs), "corpus_chars": len(cblock), "corpus_sha256": corpus_sha,
        "steps": steps,
        "final_answer": synth.get("parsed"),
        "totals": {
            "llm_calls": sum(s["llm_calls"] for s in steps),
            "input_tokens": sum(s["input_tokens"] for s in steps),
            "output_tokens": sum(s["output_tokens"] for s in steps),
            "total_tokens": sum(s["total_tokens"] for s in steps),
            "latency_ms": round(sum(s["latency_ms"] for s in steps), 1),
            "meko_metered_calls": 0, "meko_calls": 0, "meko_overhead_ms": 0.0,
            "meko_response_bytes": 0,
        },
        "meko": None,
    }
    return trace


# ---------------------------------------------------------------------------
# Meko arm unit
# ---------------------------------------------------------------------------
def chunks_block(chunks: list[dict]) -> str:
    out = []
    for i, c in enumerate(chunks, 1):
        out.append(f"[{i}] doc={c['doc']} | relevance={c['score']:.3f} | match={c.get('match_type','')}\n{c['text']}")
    return "\n\n".join(out)


def memory_block(hits: list[dict]) -> str:
    if not hits:
        return "(no memory hits)"
    out = []
    for i, h in enumerate(hits, 1):
        out.append(f"[M{i}] score={h.get('score')} id={h.get('memory_id')}\n{h.get('memory','')}")
    return "\n\n".join(out)


class MekoOps:
    """Collects Meko call metadata for one unit."""

    def __init__(self, mm: MeteredMeko, unit: str, task_id: str, scale: str,
                 retrieval_version: str = "v1"):
        self.mm = mm
        self.unit = unit
        self.task_id = task_id
        self.scale = scale
        self.retrieval_version = retrieval_version
        self.ops: list[dict] = []

    def call(self, tool: str, args: dict, agent: str) -> dict:
        t0 = time.time()
        res = self.mm.call(tool, args, tag={"unit": self.unit, "task_id": self.task_id,
                                            "scale": self.scale, "agent": agent,
                                            "retrieval_version": self.retrieval_version})
        dt = round((time.time() - t0) * 1000, 1)
        payload = res.get("payload")
        nbytes = len(json.dumps(payload, ensure_ascii=False).encode("utf-8")) if payload is not None else 0
        self.ops.append({"tool": tool, "agent": agent, "latency_ms": dt, "response_bytes": nbytes,
                         "ok": not res.get("is_error")})
        return res


def _search_once(ops: MekoOps, mm: MeteredMeko, conv: str, agent_id: str, query: str,
                 agent_label: str, limit: int = 10) -> tuple[list[dict], dict]:
    res = ops.call("context_search", {
        "query": query, "conversation_id": conv, "agent_id": agent_id,
        "datapack_id": DATAPACK_ID, "limit": limit,
    }, agent_label)
    payload = res.get("payload") or {}
    buckets = payload.get("results") or {}
    kb = buckets.get("knowledge_base") or []
    chunks = []
    for c in kb:
        text = c.get("chunk_text") or ""
        doc = corpus.resolve_chunk_doc(text, c.get("document_id", ""))
        chunks.append({"chunk_id": c.get("id"), "doc": doc,
                       "score": float(c.get("rerank_score") or 0),
                       "distance": c.get("distance"), "match_type": c.get("match_type"),
                       "text": text})
    meta = {"match_quality": payload.get("match_quality"), "agent_hint": payload.get("agent_hint"),
            "token_savings": payload.get("token_savings"), "returned_kb_chunks": len(kb),
            "memory_bucket": len(buckets.get("memory") or []),
            "conversation_bucket": len(buckets.get("conversation") or [])}
    return chunks, meta


def context_search_merged(ops: MekoOps, mm: MeteredMeko, conv: str, agent_id: str,
                          queries: list[str], agent_label: str, top_k: int = TOP_K,
                          per_doc_cap: int = PER_DOC_CAP) -> tuple[list[dict], dict]:
    """Run one or more focused context_search queries, merge by chunk id, then pick a
    relevance-ranked, document-diversified slice (<= per_doc_cap chunks per document)."""
    pool: dict[str, dict] = {}
    per_query = []
    for q in queries:
        chunks, meta = _search_once(ops, mm, conv, agent_id, q, agent_label)
        per_query.append({"query": q, "returned": len(chunks),
                          "match_quality": meta.get("match_quality"),
                          "token_savings": meta.get("token_savings")})
        for c in chunks:
            cid = c["chunk_id"]
            if cid not in pool or c["score"] > pool[cid]["score"]:
                pool[cid] = c
    ranked = sorted(pool.values(), key=lambda c: c["score"], reverse=True)
    counts: dict[str, int] = {}
    selected = []
    for c in ranked:
        if counts.get(c["doc"], 0) >= per_doc_cap:
            continue
        counts[c["doc"]] = counts.get(c["doc"], 0) + 1
        selected.append(c)
        if len(selected) >= top_k:
            break
    meta = {"queries": per_query, "pool_size": len(ranked), "selected": len(selected),
            "per_doc_cap": per_doc_cap, "top_k": top_k}
    return selected, meta


def task_entities(task: dict) -> list[dict]:
    """Rule-based vendor entity extraction: KB document titles found in the task question
    (falling back to the task title). No ground-truth or per-task answer mapping is used."""
    ents = corpus.entities_in_text(task.get("question", ""))
    if not ents:
        ents = corpus.entities_in_text(task.get("title", ""))
    return ents


def scout_queries_v2(entity_names: list[str]) -> list[str]:
    qs = []
    for e in entity_names:
        qs.append(f"{e} {ELIGIBILITY_ASPECT}")
        qs.append(f"{e} {PRICING_ASPECT}")
    return qs


def verifier_queries_v2(entity_names: list[str]) -> list[str]:
    qs = ["Team Atlas Procurement Policy v3.3 hard rules P1 P2 P3 P4 P5 P6 P7 blocker codes"]
    for e in entity_names:
        qs.append(f"{e} {VERIFIER_ASPECT}")
    return qs


def synth_queries_v2(entity_names: list[str]) -> list[str]:
    return [f"{e} {SYNTH_ASPECT}" for e in entity_names]


def select_entity_split_chunks(candidates: list[dict], entity_docs: list[str],
                               top_k: int = TOP_K_V2, per_doc_cap: int = PER_DOC_CAP_V2) -> list[dict]:
    """Pick chunks so every entity document gets fair coverage (round-robin) instead of being
    crowded out by one document or by global policy chunks. Global policy/changelog chunks keep a
    small reserved quota. The rule only depends on the KB document titles / doc roles."""
    if not entity_docs:
        ranked = sorted(candidates, key=lambda c: c["score"], reverse=True)
        counts: dict[str, int] = {}
        out = []
        for c in ranked:
            if counts.get(c["doc"], 0) >= per_doc_cap:
                continue
            counts[c["doc"]] = counts.get(c["doc"], 0) + 1
            out.append(c)
            if len(out) >= top_k:
                break
        return out

    by_doc: dict[str, list[dict]] = {}
    for c in sorted(candidates, key=lambda c: c["score"], reverse=True):
        by_doc.setdefault(c["doc"], []).append(c)

    selected: list[dict] = []
    selected_ids: set = set()
    counts: dict[str, int] = {}

    def take(c: dict) -> None:
        if c["chunk_id"] in selected_ids or counts.get(c["doc"], 0) >= per_doc_cap:
            return
        selected.append(c)
        selected_ids.add(c["chunk_id"])
        counts[c["doc"]] = counts.get(c["doc"], 0) + 1

    # 1) reserved quota for the global policy/changelog docs (if those chunks are in the pool)
    for doc, quota in GLOBAL_QUOTA_V2:
        for c in by_doc.get(doc, [])[:quota]:
            if len(selected) >= top_k:
                break
            take(c)

    # 2) round-robin across the entities named in the question
    progress = True
    while len(selected) < top_k and progress:
        progress = False
        for doc in entity_docs:
            if len(selected) >= top_k:
                break
            n_taken = counts.get(doc, 0)
            lst = by_doc.get(doc, [])
            if n_taken < per_doc_cap and n_taken < len(lst):
                take(lst[n_taken])
                progress = True

    # 3) if budget remains, fill by rerank score from every allowed doc under the per-doc cap
    for c in sorted(candidates, key=lambda c: c["score"], reverse=True):
        if len(selected) >= top_k:
            break
        take(c)

    selected.sort(key=lambda c: c["score"], reverse=True)
    return selected


def context_search_entity_split(ops: MekoOps, mm: MeteredMeko, conv: str, agent_id: str,
                                queries: list[str], agent_label: str, entity_docs: list[str],
                                top_k: int = TOP_K_V2, per_doc_cap: int = PER_DOC_CAP_V2) -> tuple[list[dict], dict]:
    """Run one focused context_search per entity/aspect query, merge by chunk id, restrict to the
    named vendors' docs + global policy/changelog docs, then select with per-entity round-robin."""
    pool: dict[str, dict] = {}
    per_query = []
    for q in queries:
        chunks, meta = _search_once(ops, mm, conv, agent_id, q, agent_label, limit=20)
        per_query.append({"query": q, "returned": len(chunks),
                          "match_quality": meta.get("match_quality"),
                          "token_savings": meta.get("token_savings")})
        for c in chunks:
            cid = c["chunk_id"]
            if cid not in pool or c["score"] > pool[cid]["score"]:
                pool[cid] = c
    raw_ranked = sorted(pool.values(), key=lambda c: c["score"], reverse=True)
    allowed = set(entity_docs) | set(corpus.GLOBAL_DOCS) if entity_docs else None
    candidates = [c for c in raw_ranked if allowed is None or c["doc"] in allowed]
    selected = select_entity_split_chunks(candidates, entity_docs, top_k=top_k, per_doc_cap=per_doc_cap)
    meta = {"queries": per_query, "raw_pool_size": len(raw_ranked), "pool_size": len(candidates),
            "selected": len(selected), "per_doc_cap": per_doc_cap, "top_k": top_k,
            "allowed_docs": sorted(allowed) if allowed else None,
            "selected_docs": [c["doc"] for c in selected], "mode": "entity_split_v2"}
    return selected, meta


def memory_search_hits(ops: MekoOps, mm: MeteredMeko, conv: str, query: str, agent_label: str,
                       limit: int = 4, run_id: str | None = None) -> tuple[list[dict], dict]:
    args = {
        "query": query, "conversation_id": conv, "agent_id": MEMORY_AGENT_ID,
        "limit": limit, "datapack_id": DATAPACK_ID,
    }
    if run_id:
        args["run_id"] = run_id
    res = ops.call("memory_search", args, agent_label)
    payload = res.get("payload") or {}
    raw = payload.get("results") or []
    hits = []
    for h in raw:
        if not isinstance(h, dict):
            continue
        hits.append({"memory_id": h.get("id"), "memory": h.get("memory") or h.get("text") or "",
                     "score": h.get("score"), "metadata": h.get("metadata")})
    return hits, {"n_hits": len(hits), "run_id": run_id}


def memory_add(ops: MekoOps, mm: MeteredMeko, conv: str, text: str, meta: dict, agent_label: str) -> dict:
    res = ops.call("memory_add", {
        "text": text, "conversation_id": conv, "agent_id": MEMORY_AGENT_ID,
        "metadata": json.dumps(meta, ensure_ascii=False), "datapack_id": DATAPACK_ID,
    }, agent_label)
    payload = res.get("payload") or {}
    first = (payload.get("results") or [{}])[0] if isinstance(payload.get("results"), list) else {}
    return {"memory_id": first.get("id"), "event": first.get("event"),
            "memory": first.get("memory"), "text_chars": len(text)}


def create_conversation(ops: MekoOps, mm: MeteredMeko, agent_id: str, title: str, meta: dict) -> str:
    res = ops.call("conversation_create", {
        "agent_id": agent_id, "datapack_id": DATAPACK_ID, "title": title,
        "metadata": json.dumps(meta, ensure_ascii=False),
    }, agent_id.split(":")[-1])
    payload = res.get("payload") or {}
    conv = payload.get("id") or payload.get("conversation_id")
    if not conv:
        raise RuntimeError(f"conversation_create returned no id: {payload}")
    return conv


def record_turn(ops: MekoOps, mm: MeteredMeko, conv: str, agent_id: str, task: dict, role: str,
                step: dict, extra_meta: dict) -> dict:
    parsed = step.get("parsed")
    rationale = ""
    if isinstance(parsed, dict):
        rationale = str(parsed.get("rationale") or "")[:400]
    reasoning = rationale or f"{role} step completed with {step.get('input_tokens', 0)} input tokens."
    plan_map = {
        "scout": ["Run Meko context_search for the task question",
                  "Draft the structured answer from the top-ranked chunks",
                  "Write the draft finding to shared memory with memory_add"],
        "verifier": ["Read the ScoutAgent finding from Meko memory_search",
                     "Run Meko context_search for policy rules and changelog updates",
                     "Verify every field, write corrections to shared memory"],
        "synth": ["Read Scout and Verifier findings from Meko memory_search",
                  "Run Meko context_search for exact citation clauses",
                  "Produce the final JSON decision brief in the recorded conversation turn"],
    }
    am = ops.call("conversation_add_message", {
        "conversation_id": conv, "agent_id": agent_id,
        "input": f"[{task['id']}] {task['question']}"[:2400],
        "output": (step.get("raw_text") or json.dumps(parsed, ensure_ascii=False))[:6000],
        "reasoning": reasoning,
        "metadata": json.dumps({"task_id": task["id"], "role": role, **extra_meta}, ensure_ascii=False),
        "plan": plan_map[role],
        "seed": f"tokenledger-{ops.unit}-{role}",
        "datapack_id": DATAPACK_ID,
    }, role)
    message_id = (am.get("payload") or {}).get("message_id")
    ops.call("track_token_usage", {
        "conversation_id": conv, "name": "LLM Response",
        "input_tokens": int(step.get("input_tokens") or 0),
        "output_tokens": int(step.get("output_tokens") or 0),
        "total_tokens": int(step.get("total_tokens") or 0),
        "model": step.get("model"), "message_id": message_id, "datapack_id": DATAPACK_ID,
    }, role)
    return {"message_id": message_id, "status": (am.get("payload") or {}).get("status")}


def scout_memory_text(task: dict, parsed: dict | None) -> str:
    return (f"[TOKENLEDGER][{task['id']}][SCOUT] ScoutAgent draft for {task['title']}: "
            + json.dumps(parsed, ensure_ascii=False))


def verifier_memory_text(task: dict, parsed: dict | None) -> str:
    if not isinstance(parsed, dict):
        return f"[TOKENLEDGER][{task['id']}][VERIFIER] VerifierAgent produced no parsed answer."
    ans = {k: v for k, v in parsed.items() if k != "corrections"}
    corr = parsed.get("corrections")
    if corr:
        corr_txt = json.dumps(corr, ensure_ascii=False)
        return (f"[TOKENLEDGER][{task['id']}][VERIFIER] VERIFIED ANSWER with CORRECTIONS for {task['title']}: "
                + json.dumps(ans, ensure_ascii=False) + " CORRECTIONS: " + corr_txt)
    return (f"[TOKENLEDGER][{task['id']}][VERIFIER] VERIFIED ANSWER for {task['title']} "
            f"(Scout draft confirmed, no corrections): " + json.dumps(ans, ensure_ascii=False))


def run_meko_unit(unit: str, task: dict, scale: str, mm: MeteredMeko,
                  retrieval_version: str = "v1") -> dict:
    ops = MekoOps(mm, unit, task["id"], scale, retrieval_version=retrieval_version)
    v2 = retrieval_version == "v2"
    entities = task_entities(task) if v2 else []
    entity_names = [e["name"] for e in entities]
    entity_docs = [e["doc"] for e in entities]
    svc = ", ".join(entity_names) if entity_names else SERVICES.get(task["id"], task["title"])

    def cached_or_run(role: str, fn):
        p = state_path(unit, role, retrieval_version)
        cached = load_json(p)
        if cached:
            return cached
        start = len(ops.ops)
        out = fn()
        out["meko_ops"] = ops.ops[start:]
        save_json(p, out)
        return out

    def search_chunks(conv: str, agent_id: str, queries: list[str], agent_label: str):
        if v2:
            return context_search_entity_split(ops, mm, conv, agent_id, queries, agent_label,
                                                entity_docs=entity_docs)
        return context_search_merged(ops, mm, conv, agent_id, queries, agent_label)

    def mem_meta(role: str) -> dict:
        return {"task_id": task["id"], "role": role, "unit": unit,
                "retrieval_version": retrieval_version}

    # ---------------- ScoutAgent ----------------
    def do_scout():
        agent_id = AGENT_IDS["scout"]
        conv = create_conversation(ops, mm, agent_id, f"TokenLedger {task['id']} [{scale}] Scout",
                                   {"task_id": task["id"], "role": "scout"})
        if v2 and entity_names:
            queries = scout_queries_v2(entity_names)
        else:
            queries = [
                f"{svc} free tier signup verification credit card SMS KYC region availability Singapore commercial use",
                f"{svc} free tier specifications limits quota credit billing auto-recharge hard cap December 2026 changelog update",
            ]
        chunks, cs_meta = search_chunks(conv, agent_id, queries, "scout")
        user = prompts.meko_scout(task, chunks_block(chunks))
        step = run_llm_step("scout", prompts.SCOUT_SYS, user)
        step["user_prompt_chars"] = len(user)
        mem = memory_add(ops, mm, conv, scout_memory_text(task, step.get("parsed")),
                         mem_meta("scout"), "scout")
        return {"step": step, "conversation_id": conv, "chunks": chunks, "context_search_meta": cs_meta,
                "memory_write": mem, "agent_id": agent_id}

    scout = cached_or_run("scout", do_scout)

    # ---------------- VerifierAgent ----------------
    def do_verifier():
        agent_id = AGENT_IDS["verifier"]
        conv = create_conversation(ops, mm, agent_id, f"TokenLedger {task['id']} [{scale}] Verifier",
                                   {"task_id": task["id"], "role": "verifier"})
        q_mem = f"{task['id']} ScoutAgent draft answer {task['title']}"
        if v2:
            hits, ms_meta = memory_search_hits(
                ops, mm, conv, query=q_mem, agent_label="verifier", limit=5,
                run_id=scout["conversation_id"])
            if not hits:
                raw_hits, raw_meta = memory_search_hits(ops, mm, conv, query=q_mem, agent_label="verifier", limit=8)
                prefix = f"[TOKENLEDGER][{task['id']}][SCOUT]"
                hits = [h for h in raw_hits if str(h.get("memory") or "").startswith(prefix)]
                ms_meta = {"run_id": scout["conversation_id"], "n_hits": len(hits),
                           "fallback_unscoped": True, "fallback": raw_meta}
        else:
            hits, ms_meta = memory_search_hits(
                ops, mm, conv, query=q_mem, agent_label="verifier", limit=3)
        if v2 and entity_names:
            queries = verifier_queries_v2(entity_names)
        else:
            queries = [
                f"Team Atlas Procurement Policy v3.3 hard rules P1 P2 P3 P4 P5 P6 P7 blocker codes {svc}",
                f"{svc} free tier signup verification credit card SMS KYC region Singapore commercial use billing limits December 2026 changelog update",
            ]
        chunks, cs_meta = search_chunks(conv, agent_id, queries, "verifier")
        user = prompts.meko_verifier(task, memory_block(hits), chunks_block(chunks))
        step = run_llm_step("verifier", prompts.VERIFIER_SYS, user)
        step["user_prompt_chars"] = len(user)
        mem = memory_add(ops, mm, conv, verifier_memory_text(task, step.get("parsed")),
                         mem_meta("verifier"), "verifier")
        return {"step": step, "conversation_id": conv, "memory_hits": hits, "memory_search_meta": ms_meta,
                "chunks": chunks, "context_search_meta": cs_meta, "memory_write": mem,
                "agent_id": agent_id}

    verifier = cached_or_run("verifier", do_verifier)

    # ---------------- SynthesizerAgent ----------------
    def do_synth():
        agent_id = AGENT_IDS["synthesizer"]
        conv = create_conversation(ops, mm, agent_id, f"TokenLedger {task['id']} [{scale}] Synthesizer",
                                   {"task_id": task["id"], "role": "synthesizer"})
        q_mem = f"{task['id']} verified findings corrections {task['title']}"
        if v2:
            # Scope each memory_search to the current run's conversations (run_id) so a rerun
            # never mixes v1 memories (or other tasks' memories) into the v2 shared memory.
            hits_scout, ms1 = memory_search_hits(
                ops, mm, conv, query=q_mem, agent_label="synthesizer", limit=3,
                run_id=scout["conversation_id"])
            hits_ver, ms2 = memory_search_hits(
                ops, mm, conv, query=q_mem, agent_label="synthesizer", limit=3,
                run_id=verifier["conversation_id"])
            hits, seen = [], set()
            for h in hits_scout + hits_ver:
                key = h.get("memory_id") or h.get("memory")
                if key in seen:
                    continue
                seen.add(key)
                hits.append(h)
            if not hits:
                raw_hits, raw_meta = memory_search_hits(ops, mm, conv, query=q_mem,
                                                         agent_label="synthesizer", limit=10)
                pref_v = f"[TOKENLEDGER][{task['id']}][VERIFIER]"
                pref_s = f"[TOKENLEDGER][{task['id']}][SCOUT]"
                hits = [h for h in raw_hits
                        if str(h.get("memory") or "").startswith(pref_v) or str(h.get("memory") or "").startswith(pref_s)]
                ms_meta = {"run_ids": [scout["conversation_id"], verifier["conversation_id"]],
                           "n_hits": len(hits), "fallback_unscoped": True, "fallback": raw_meta}
            else:
                ms_meta = {"run_ids": [scout["conversation_id"], verifier["conversation_id"]],
                           "n_hits": len(hits), "searches": [ms1, ms2]}
        else:
            hits, ms_meta = memory_search_hits(
                ops, mm, conv, query=q_mem, agent_label="synthesizer", limit=4)
        if v2 and entity_names:
            queries = synth_queries_v2(entity_names)
        else:
            queries = [
                f"{svc} free tier {task['title']} final answer policy hard rules blocker codes December 2026 changelog citations",
            ]
        chunks, cs_meta = search_chunks(conv, agent_id, queries, "synthesizer")
        user = prompts.meko_synth(task, memory_block(hits), chunks_block(chunks))
        step = run_llm_step("synth", prompts.SYNTH_SYS, user)
        step["user_prompt_chars"] = len(user)
        turn = record_turn(ops, mm, conv, agent_id, task, "synth", step,
                           {"n_chunks": len(chunks), "docs": [c["doc"] for c in chunks],
                            "n_memory_hits": len(hits), "retrieval_version": retrieval_version})
        return {"step": step, "conversation_id": conv, "memory_hits": hits, "memory_search_meta": ms_meta,
                "chunks": chunks, "context_search_meta": cs_meta, "turn": turn, "agent_id": agent_id}

    synth = cached_or_run("synth", do_synth)

    all_ops = list(scout.get("meko_ops") or []) + list(verifier.get("meko_ops") or []) + list(synth.get("meko_ops") or [])
    steps = [scout["step"], verifier["step"], synth["step"]]
    metered_tools = ("context_search", "memory_search", "memory_add", "conversation_add_message")
    meko_overhead_ms = round(sum(o["latency_ms"] for o in all_ops), 1)
    meko_bytes = sum(o["response_bytes"] for o in all_ops)
    meko_metered = sum(1 for o in all_ops if o["tool"] in metered_tools)
    trace = {
        "unit": unit, "task_id": task["id"], "arm": "meko", "scale": scale,
        "retrieval_version": retrieval_version, "entities": entities,
        "steps": steps,
        "final_answer": synth["step"].get("parsed"),
        "totals": {
            "llm_calls": sum(s["llm_calls"] for s in steps),
            "input_tokens": sum(s["input_tokens"] for s in steps),
            "output_tokens": sum(s["output_tokens"] for s in steps),
            "total_tokens": sum(s["total_tokens"] for s in steps),
            "latency_ms": round(sum(s["latency_ms"] for s in steps), 1),
            "meko_metered_calls": meko_metered,
            "meko_calls": len(all_ops),
            "meko_overhead_ms": meko_overhead_ms,
            "meko_response_bytes": meko_bytes,
        },
        "meko": {
            "retrieval_version": retrieval_version, "entities": entities,
            "scout": {"conversation_id": scout["conversation_id"], "chunks": scout["chunks"],
                      "context_search_meta": scout["context_search_meta"],
                      "memory_write": scout["memory_write"]},
            "verifier": {"conversation_id": verifier["conversation_id"],
                         "memory_hits": verifier["memory_hits"],
                         "memory_search_meta": verifier["memory_search_meta"],
                         "chunks": verifier["chunks"], "context_search_meta": verifier["context_search_meta"],
                         "memory_write": verifier["memory_write"]},
            "synthesizer": {"conversation_id": synth["conversation_id"],
                            "memory_hits": synth["memory_hits"],
                            "memory_search_meta": synth["memory_search_meta"],
                            "chunks": synth["chunks"], "context_search_meta": synth["context_search_meta"],
                            "turn": synth["turn"]},
            "ops": all_ops,
        },
    }
    return trace


# ---------------------------------------------------------------------------
# unit list + stages
# ---------------------------------------------------------------------------
def unit_list(stage: str) -> list[tuple[str, str, str, str]]:
    """Return [(unit, task_id, scale, arm)] in execution order."""
    out = []
    if stage == "main":
        for t in TASKS:
            out.append((f"main:1x:baseline:{t['id']}", t["id"], "1x", "baseline"))
            out.append((f"main:1x:meko:{t['id']}", t["id"], "1x", "meko"))
    elif stage in ("scale_2x", "scale_3x"):
        scale = "2x" if stage == "scale_2x" else "3x"
        for tid in SCALE_TASKS:
            out.append((f"scale:{scale}:baseline:{tid}", tid, scale, "baseline"))
            out.append((f"scale:{scale}:meko:{tid}", tid, scale, "meko"))
    else:
        raise ValueError(stage)
    return out


def dry_run() -> int:
    print("TokenLedger dry check (no network calls)")
    print(f"tasks: {len(TASKS)}  scales: {list(corpus.SCALES)}")
    for s in corpus.SCALES:
        docs = corpus.docs_for_scale(s)
        chars = sum(len(t) for _, t in docs)
        print(f"  scale {s}: {len(docs)} docs, {chars} chars (~{chars // 4} tokens)")
    print("units per stage: main=%d scale_2x=%d scale_3x=%d" % (
        len(unit_list("main")), len(unit_list("scale_2x")), len(unit_list("scale_3x"))))
    done = sum(1 for u, *_ in [x for st in ("main", "scale_2x", "scale_3x") for x in unit_list(st)]
               if trace_path(u).exists())
    print(f"completed trace files: {done}")
    print("runner plan:", llm.RUNNER_PLAN[0], "(fallbacks:", [p[0] for p in llm.RUNNER_PLAN[1:]], ")")
    print("judge plan:", llm.JUDGE_PLAN[0], "(fallback:", llm.JUDGE_PLAN[1][0], ")")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--mode", choices=["dry", "live"], default="dry")
    ap.add_argument("--stage", choices=["main", "scale_2x", "scale_3x"], default="main")
    ap.add_argument("--max-seconds", type=float, default=240.0)
    ap.add_argument("--only-unit", default=None)
    ap.add_argument("--only-tasks", default=None, help="comma-separated task ids, e.g. T06,T09,T10")
    ap.add_argument("--retrieval-version", choices=["v1", "v2"], default="v1",
                    help="v1 = original merged retrieval (existing traces); v2 = entity-split retrieval")
    args = ap.parse_args()

    if args.mode == "dry":
        return dry_run()

    t_start = time.time()
    units = unit_list(args.stage)
    if args.only_unit:
        units = [u for u in units if u[0] == args.only_unit]
    if args.only_tasks:
        wanted = {x.strip() for x in args.only_tasks.split(",") if x.strip()}
        units = [u for u in units if u[1] in wanted]
    mcp = MekoMCP()
    mcp.initialize()
    mm = MeteredMeko(mcp, LEDGER, budget=MEKO_BUDGET)

    done = skipped = 0
    for unit, task_id, scale, arm in units:
        # Baseline arm has no retrieval version: its existing v1 trace always matches.
        effective_version = "v1" if arm == "baseline" else args.retrieval_version
        existing = load_json(trace_path(unit)) if trace_path(unit).exists() else None
        if existing and existing.get("retrieval_version", "v1") == effective_version:
            skipped += 1
            continue
        if time.time() - t_start > args.max_seconds:
            print(f"TIME BUDGET reached after {done} units")
            break
        task = TASK_BY_ID[task_id]
        t0 = time.time()
        if arm == "baseline":
            trace = run_baseline_unit(unit, task, scale)
        else:
            trace = run_meko_unit(unit, task, scale, mm, retrieval_version=args.retrieval_version)
        save_json(trace_path(unit), trace)
        done += 1
        tot = trace["totals"]
        print(f"[{time.strftime('%H:%M:%S')}] DONE {unit} in {time.time()-t0:.1f}s "
              f"in={tot['input_tokens']} out={tot['output_tokens']} llm_calls={tot['llm_calls']} "
              f"meko_metered={tot['meko_metered_calls']} (ledger metered total={mm.metered_count()})")

    remaining = sum(1 for (u, _tid, _sc, arm) in units if not trace_path(u).exists() or
                    (load_json(trace_path(u)) or {}).get("retrieval_version", "v1")
                    != ("v1" if arm == "baseline" else args.retrieval_version))
    print(json.dumps({"stage": args.stage, "newly_done": done, "skipped_existing": skipped,
                      "remaining_in_stage": remaining,
                      "meko_metered_total": mm.metered_count()}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
