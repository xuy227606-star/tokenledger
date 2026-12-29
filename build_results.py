#!/usr/bin/env python3
"""Aggregate the real benchmark traces into results/benchmark.json.

Reads:
  results/traces/*.json        per-unit traces (3 agent steps + Meko trace snapshot)
  results/judge_scores.json    independent LLM-judge scores (gpt-oss-120b via groq)
  results/meko_ledger.json     every Meko MCP call (latency, response bytes, metered flag)
  results/kb_manifest.json     knowledge-base upload manifest (42 docs)
  results/ground_truth_validation.json
Writes:
  results/benchmark.json
"""
from __future__ import annotations

import hashlib
import json
import statistics
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

from agentlib import corpus, scoring, llm  # noqa: E402

RESULTS = ROOT / "results"
TRACES = RESULTS / "traces"
TASKS_JSON = json.loads((ROOT / "tasks" / "tasks.json").read_text())
TASKS = TASKS_JSON["tasks"]

METERED_TOOLS = ("context_search", "memory_search", "memory_add", "conversation_add_message", "knowledgebase_search")


def load(p: Path, default=None):
    return json.loads(p.read_text()) if p.exists() else default


def stats(vals: list[float]) -> dict:
    vals = [float(v) for v in vals]
    if not vals:
        return {}
    return {"mean": round(statistics.mean(vals), 2), "median": round(statistics.median(vals), 2),
            "min": round(min(vals), 2), "max": round(max(vals), 2), "sum": round(sum(vals), 2)}


def pct(before: float, after: float) -> float:
    return round((before - after) / before * 100.0, 2) if before else 0.0


def trace_key(stage: str, scale: str, arm: str, task_id: str) -> str:
    return f"{stage}:{scale}:{arm}:{task_id}"


def load_trace(stage: str, scale: str, arm: str, task_id: str) -> dict:
    return json.loads((TRACES / f"{stage}__{scale}__{arm}__{task_id}.json").read_text())


def summarize_trace(tr: dict, judge: dict) -> dict:
    tot = tr["totals"]
    steps = tr["steps"]
    out = {
        "score_deterministic": None,
        "score_judge": judge.get("judge_score"),
        "judge_notes": judge.get("notes"),
        "input_tokens": tot["input_tokens"],
        "output_tokens": tot["output_tokens"],
        "total_tokens": tot["total_tokens"],
        "llm_calls": tot["llm_calls"],
        "retries": sum(int(s.get("repairs") or 0) for s in steps),
        "latency_ms": tot["latency_ms"],
        "meko_metered_calls": tot.get("meko_metered_calls", 0),
        "meko_calls": tot.get("meko_calls", 0),
        "meko_overhead_ms": tot.get("meko_overhead_ms", 0.0),
        "meko_response_bytes": tot.get("meko_response_bytes", 0),
        "all_steps_parsed": all(bool(s.get("parse_ok")) for s in steps),
        "providers": sorted({s.get("provider") for s in steps if s.get("provider")}),
    }
    if tr.get("arm") == "meko":
        out["retrieval_version"] = tr.get("retrieval_version", "v1")
        out["entities"] = [e.get("name") for e in (tr.get("entities") or [])]
    return out


def meko_extras(tr: dict) -> dict:
    m = tr.get("meko") or {}
    scout = m.get("scout", {})
    ver = m.get("verifier", {})
    syn = m.get("synthesizer", {})
    docs = sorted({c["doc"] for key in ("scout", "verifier", "synthesizer")
                   for c in (m.get(key, {}).get("chunks") or [])})
    ver_parsed = tr["steps"][1].get("parsed") if len(tr["steps"]) > 1 else None
    corrections = []
    if isinstance(ver_parsed, dict) and isinstance(ver_parsed.get("corrections"), list):
        corrections = ver_parsed["corrections"]
    factual = [c for c in corrections if isinstance(c, dict) and not str(c.get("field", "")).startswith("citations")]
    scout_mem = (scout.get("memory_write") or {}).get("memory_id")
    ver_mem = (ver.get("memory_write") or {}).get("memory_id")
    v_hit_ids = [h.get("memory_id") for h in (ver.get("memory_hits") or [])]
    s_hit_ids = [h.get("memory_id") for h in (syn.get("memory_hits") or [])]
    q_by_agent = {}
    for role in ("scout", "verifier", "synthesizer"):
        meta = m.get(role, {}).get("context_search_meta") or {}
        q_by_agent[role] = len(meta.get("queries") or [])
    return {
        "retrieved_docs": docs,
        "n_chunks_retrieved": sum(len(m.get(k, {}).get("chunks") or []) for k in ("scout", "verifier", "synthesizer")),
        "context_search_queries_by_agent": q_by_agent,
        "context_search_calls": sum(q_by_agent.values()),
        "scout_memory_id": scout_mem,
        "verifier_memory_id": ver_mem,
        "scout_memory_reused_by_verifier": bool(scout_mem and scout_mem in v_hit_ids),
        "verifier_memory_reused_by_synthesizer": bool(ver_mem and ver_mem in s_hit_ids),
        "corrections_count": len(corrections),
        "factual_corrections_count": len(factual),
        "corrections": corrections,
    }


def ablation_side(tr: dict, judge_entry: dict, task: dict) -> dict:
    """Compact per-arm summary used by the v1 -> v2 ablation table."""
    tot = tr["totals"]
    ex = meko_extras(tr)
    return {
        "retrieval_version": tr.get("retrieval_version", "v1"),
        "entities": [e.get("name") for e in (tr.get("entities") or [])],
        "input_tokens": tot["input_tokens"],
        "output_tokens": tot["output_tokens"],
        "total_tokens": tot["total_tokens"],
        "llm_calls": tot["llm_calls"],
        "meko_metered_calls": tot.get("meko_metered_calls", 0),
        "meko_calls": tot.get("meko_calls", 0),
        "meko_overhead_ms": tot.get("meko_overhead_ms", 0.0),
        "score_deterministic": scoring.score_answer(task, tr.get("final_answer"))["score"],
        "score_judge": judge_entry.get("judge_score"),
        "judge_notes": judge_entry.get("notes"),
        "retrieved_docs": ex["retrieved_docs"],
        "n_chunks_retrieved": ex["n_chunks_retrieved"],
        "context_search_queries_by_agent": ex["context_search_queries_by_agent"],
        "context_search_calls": ex["context_search_calls"],
        "corrections_count": ex["corrections_count"],
        "factual_corrections_count": ex["factual_corrections_count"],
    }


def main() -> int:
    judge = load(RESULTS / "judge_scores.json", {})
    ledger = load(RESULTS / "meko_ledger.json", [])
    kb = load(RESULTS / "kb_manifest.json", [])

    tasks_out = []
    for t in TASKS:
        tid = t["id"]
        row = {"id": tid, "title": t["title"], "question": t["question"]}
        for arm in ("baseline", "meko"):
            tr = load_trace("main", "1x", arm, tid)
            j = judge.get(trace_key("main", "1x", arm, tid), {})
            rec = summarize_trace(tr, j)
            rec["score_deterministic"] = scoring.score_answer(t, tr.get("final_answer"))["score"]
            if arm == "meko":
                rec.update(meko_extras(tr))
            row[arm] = rec
        row["token_reduction_input_pct"] = pct(row["baseline"]["input_tokens"], row["meko"]["input_tokens"])
        row["token_reduction_total_pct"] = pct(row["baseline"]["total_tokens"], row["meko"]["total_tokens"])
        row["det_delta"] = round(row["meko"]["score_deterministic"] - row["baseline"]["score_deterministic"], 1)
        if row["meko"]["score_judge"] is not None and row["baseline"]["score_judge"] is not None:
            row["judge_delta"] = round(row["meko"]["score_judge"] - row["baseline"]["score_judge"], 1)
        tasks_out.append(row)

    b = [r["baseline"] for r in tasks_out]
    m = [r["meko"] for r in tasks_out]

    def field_stats(recs, field):
        return stats([r[field] for r in recs if r.get(field) is not None])

    aggregate = {
        "n_tasks": len(tasks_out),
        "score_deterministic": {"baseline": field_stats(b, "score_deterministic"),
                                "meko": field_stats(m, "score_deterministic")},
        "score_judge": {"baseline": field_stats(b, "score_judge"),
                        "meko": field_stats(m, "score_judge")},
        "input_tokens": {
            "baseline": field_stats(b, "input_tokens"), "meko": field_stats(m, "input_tokens"),
            "reduction_of_means_pct": pct(statistics.mean(r["input_tokens"] for r in b),
                                          statistics.mean(r["input_tokens"] for r in m)),
            "reduction_of_totals_pct": pct(sum(r["input_tokens"] for r in b), sum(r["input_tokens"] for r in m)),
            "per_task_reduction_pct": stats([r["token_reduction_input_pct"] for r in tasks_out]),
        },
        "output_tokens": {
            "baseline": field_stats(b, "output_tokens"), "meko": field_stats(m, "output_tokens"),
            "reduction_of_totals_pct": pct(sum(r["output_tokens"] for r in b), sum(r["output_tokens"] for r in m)),
        },
        "total_tokens": {
            "baseline": field_stats(b, "total_tokens"), "meko": field_stats(m, "total_tokens"),
            "reduction_of_means_pct": pct(statistics.mean(r["total_tokens"] for r in b),
                                          statistics.mean(r["total_tokens"] for r in m)),
            "reduction_of_totals_pct": pct(sum(r["total_tokens"] for r in b), sum(r["total_tokens"] for r in m)),
            "per_task_reduction_pct": stats([r["token_reduction_total_pct"] for r in tasks_out]),
        },
        "latency_ms": {"baseline": field_stats(b, "latency_ms"), "meko": field_stats(m, "latency_ms")},
        "llm_calls": {"baseline": field_stats(b, "llm_calls"), "meko": field_stats(m, "llm_calls")},
        "meko_overhead": {
            "metered_calls_per_task": round(statistics.mean(int(r.get("meko_metered_calls") or 0) for r in m), 2),
            "metered_calls_by_task": {row["id"]: int(row["meko"].get("meko_metered_calls") or 0) for row in tasks_out},
            "total_metered_calls_main_benchmark": sum(int(r.get("meko_metered_calls") or 0) for r in m),
            "total_meko_tool_calls_main_benchmark": sum(int(r.get("meko_calls") or 0) for r in m),
            "mean_overhead_ms_per_task": round(statistics.mean(r.get("meko_overhead_ms") or 0 for r in m), 1),
            "total_overhead_ms_main_benchmark": round(sum(r.get("meko_overhead_ms") or 0 for r in m), 1),
            "total_response_bytes_main_benchmark": sum(int(r.get("meko_response_bytes") or 0) for r in m),
            "mean_response_bytes_per_task": round(statistics.mean(r.get("meko_response_bytes") or 0 for r in m), 1),
            "overhead_pct_of_llm_latency": round(
                sum(r.get("meko_overhead_ms") or 0 for r in m) / max(1.0, sum(r["latency_ms"] for r in m)) * 100, 1),
        },
        "tasks_meko_lower_det": [r["id"] for r in tasks_out if r["meko"]["score_deterministic"] < r["baseline"]["score_deterministic"]],
        "tasks_tied_det": [r["id"] for r in tasks_out if r["meko"]["score_deterministic"] == r["baseline"]["score_deterministic"]],
        "tasks_meko_lower_judge": [r["id"] for r in tasks_out
                                   if r["meko"]["score_judge"] is not None and r["baseline"]["score_judge"] is not None
                                   and r["meko"]["score_judge"] < r["baseline"]["score_judge"]],
        "collective_learning": {
            "tasks_scout_memory_reused_by_verifier": sum(1 for r in m if r.get("scout_memory_reused_by_verifier")),
            "tasks_verifier_memory_reused_by_synthesizer": sum(1 for r in m if r.get("verifier_memory_reused_by_synthesizer")),
            "tasks_with_corrections": sum(1 for r in m if (r.get("corrections_count") or 0) > 0),
            "tasks_with_factual_corrections": sum(1 for r in m if (r.get("factual_corrections_count") or 0) > 0),
            "total_corrections": sum((r.get("corrections_count") or 0) for r in m),
            "total_factual_corrections": sum((r.get("factual_corrections_count") or 0) for r in m),
            "factual_corrections_by_task": {r["id"]: r["meko"]["factual_corrections_count"] for r in tasks_out if r["meko"].get("factual_corrections_count")},
        },
    }

    # ---- deterministic vs LLM judge agreement (main 20 answers) ----
    det_scores, judge_scores = [], []
    disagreements = []
    for r in tasks_out:
        for arm in ("baseline", "meko"):
            d = r[arm]["score_deterministic"]
            j = r[arm]["score_judge"]
            det_scores.append(d)
            if j is not None:
                judge_scores.append(j)
                if abs(d - j) >= 10:
                    disagreements.append({"task_id": r["id"], "arm": arm, "deterministic": d,
                                          "judge": j, "delta": round(j - d, 1),
                                          "judge_notes": r[arm].get("judge_notes")})
    n = len(det_scores)
    mean_det = statistics.mean(det_scores)
    mean_jud = statistics.mean(judge_scores)
    cov = sum((det_scores[i] - mean_det) * (judge_scores[i] - mean_jud) for i in range(n)) / n
    sd_det = statistics.pstdev(det_scores)
    sd_jud = statistics.pstdev(judge_scores)
    pearson = round(cov / (sd_det * sd_jud), 3) if sd_det and sd_jud else None
    judge_agreement = {
        "n_answers": n,
        "mean_abs_difference": round(statistics.mean(abs(det_scores[i] - judge_scores[i]) for i in range(n)), 2),
        "pearson_r": pearson,
        "disagreements_ge_10pts": disagreements,
        "note": "The deterministic rubric gives partial credit per field (set-F1 for blocker codes, "
                "per-field credit for facts), while the LLM judge is stricter on blocker-set errors. "
                "Any remaining gap is reported verbatim in disagreements_ge_10pts.",
    }

    # ---- v1 -> v2 ablation (T06 / T09 / T10 rerun with entity-split retrieval) ----
    v1_bench = load(RESULTS / "v1_benchmark.json", {}) or {}
    v1_bench_tasks = v1_bench.get("tasks", [])
    v1_judge = load(RESULTS / "v1_snapshots" / "judge_scores.json", {}) or {}
    ablation_tasks = []
    for tid in ("T06", "T09", "T10"):
        t = next(x for x in TASKS if x["id"] == tid)
        v1_tr_path = RESULTS / "v1_snapshots" / "traces" / f"main__1x__meko__{tid}.json"
        v1_tr = json.loads(v1_tr_path.read_text())
        v2_tr = load_trace("main", "1x", "meko", tid)
        v1_j = v1_judge.get(trace_key("main", "1x", "meko", tid), {})
        v2_j = judge.get(trace_key("main", "1x", "meko", tid), {})
        v1_side = ablation_side(v1_tr, v1_j, t)
        v2_side = ablation_side(v2_tr, v2_j, t)
        delta = {
            "input_tokens": v2_side["input_tokens"] - v1_side["input_tokens"],
            "input_tokens_change_pct": round((v2_side["input_tokens"] - v1_side["input_tokens"]) / v1_side["input_tokens"] * 100.0, 2),
            "output_tokens": v2_side["output_tokens"] - v1_side["output_tokens"],
            "total_tokens": v2_side["total_tokens"] - v1_side["total_tokens"],
            "total_tokens_change_pct": round((v2_side["total_tokens"] - v1_side["total_tokens"]) / v1_side["total_tokens"] * 100.0, 2),
            "score_deterministic": round(v2_side["score_deterministic"] - v1_side["score_deterministic"], 1),
            "score_judge": (round(v2_side["score_judge"] - v1_side["score_judge"], 1)
                            if v1_side["score_judge"] is not None and v2_side["score_judge"] is not None else None),
            "meko_metered_calls": v2_side["meko_metered_calls"] - v1_side["meko_metered_calls"],
            "context_search_calls": v2_side["context_search_calls"] - v1_side["context_search_calls"],
        }
        ablation_tasks.append({"task_id": tid, "title": t["title"], "v1": v1_side, "v2": v2_side, "delta": delta})

    def _agg10(rows):
        recs = [r["meko"] for r in rows]
        jvals = [r["score_judge"] for r in recs if r.get("score_judge") is not None]
        return {
            "input_tokens_mean": round(statistics.mean(r["input_tokens"] for r in recs), 2),
            "input_tokens_sum": sum(r["input_tokens"] for r in recs),
            "output_tokens_mean": round(statistics.mean(r["output_tokens"] for r in recs), 2),
            "total_tokens_mean": round(statistics.mean(r["total_tokens"] for r in recs), 2),
            "score_deterministic_mean": round(statistics.mean(r["score_deterministic"] for r in recs), 2),
            "score_deterministic_min": min(r["score_deterministic"] for r in recs),
            "score_judge_mean": round(statistics.mean(jvals), 2) if jvals else None,
            "score_judge_min": min(jvals) if jvals else None,
            "meko_metered_calls_sum": sum(int(r.get("meko_metered_calls") or 0) for r in recs),
            "tasks_meko_lower_det": [r["id"] for r in rows
                                      if r["meko"]["score_deterministic"] < r["baseline"]["score_deterministic"]],
        }

    agg_v1 = _agg10(v1_bench_tasks) if v1_bench_tasks else None
    agg_v2 = _agg10(tasks_out)
    ablation = {
        "title": "v1 -> v2 ablation: per-entity split retrieval on T06 / T09 / T10 (Meko arm, same model, temperature 0)",
        "what_changed": [
            "Entity detection is rule-based from the KB document titles found in the task question (no per-task answer mapping).",
            "Multi-entity questions issue separate focused context_search calls per entity (Scout: eligibility + pricing aspects per entity; Verifier: policy + one query per entity; Synthesizer: one citation query per entity).",
            "Chunk selection restricts to the named vendors' documents + policy/changelog docs and uses round-robin per entity (<=12 chunks, <=6 per doc) instead of global top-8 / <=3 per doc.",
            "v2 memory_search is scoped by run_id to the current run's Scout/Verifier conversations so a rerun cannot mix in v1 memories.",
            "Generic prompt fix: all three agents are told that schema words like \"number\" are type placeholders and must never be copied literally (applies equally to every task; T10 v1 had copied \"number\" into two fields).",
        ],
        "unchanged": "Baseline arm and tasks T01-T05, T07, T08 are identical in v1 and v2. Baselines never changed; their traces are untouched.",
        "v1_snapshot": {
            "benchmark": "results/v1_benchmark.json",
            "folder": "results/v1_snapshots/",
            "traces": ["results/v1_snapshots/traces/main__1x__meko__T06.json",
                       "results/v1_snapshots/traces/main__1x__meko__T09.json",
                       "results/v1_snapshots/traces/main__1x__meko__T10.json"],
            "judge_scores": "results/v1_snapshots/judge_scores.json",
            "meko_ledger": "results/v1_snapshots/meko_ledger.json",
        },
        "tasks": ablation_tasks,
        "aggregate_10_tasks": {
            "v1": agg_v1, "v2": agg_v2,
            "delta": {
                "input_tokens_mean": round(agg_v2["input_tokens_mean"] - agg_v1["input_tokens_mean"], 2) if agg_v1 else None,
                "total_tokens_mean": round(agg_v2["total_tokens_mean"] - agg_v1["total_tokens_mean"], 2) if agg_v1 else None,
                "score_deterministic_mean": round(agg_v2["score_deterministic_mean"] - agg_v1["score_deterministic_mean"], 2) if agg_v1 else None,
                "score_judge_mean": (round(agg_v2["score_judge_mean"] - agg_v1["score_judge_mean"], 2)
                                     if agg_v1 and agg_v1.get("score_judge_mean") is not None and agg_v2.get("score_judge_mean") is not None else None),
                "meko_metered_calls_sum": agg_v2["meko_metered_calls_sum"] - agg_v1["meko_metered_calls_sum"] if agg_v1 else None,
            },
        },
        "honest_notes": [
            "v2 fixes all retrieval-caused errors on T06 and T09 (rubric 84.7 -> 100 and 73.5 -> 100; judge 80 -> 100 and 55 -> 100).",
            "T10 improves from rubric 67.1 / judge 17 to rubric 90.0 / judge 88; one fact (northstar_free_minutes) is still missing because the Northstar 'Free tier' chunk was not retrieved on any of the 3 per-entity queries. The model returned null and said so in rationale instead of copying the schema placeholder.",
            "Entity splitting increases Meko metered calls on multi-entity tasks (T09/T10: 10 -> 19 each because each entity gets its own context_search calls). T06 stays 2+2+1 queries and goes 10 -> 11 only because the Synthesizer now does two run_id-scoped memory_search calls (Scout memory + Verifier memory) instead of one unscoped search.",
            "Token cost is honest: T09 input tokens rise +9.9% (4,889 -> 5,371) because 12 chunks are retrieved instead of 6-8; T06 and T10 input tokens fall slightly (5,203 -> 4,803 and 6,165 -> 5,948) because unrelated vendor chunks are filtered out.",
            "Total Meko ledger: 173 metered calls in v1 + 8 v2 design probes + 49 v2 rerun calls = 230 / self-imposed budget 250 (real free tier allows 1,000 searches per tool).",
        ],
    }

    # ---- scale curve (1x from main, 3x from scale stage) ----
    corpus_stats = {}
    for s in ("1x", "2x", "3x"):
        docs = corpus.docs_for_scale(s)
        text = corpus.corpus_block(docs)
        corpus_stats[s] = {"docs": len(docs), "chars": len(text),
                           "sha256": hashlib.sha256(text.encode("utf-8")).hexdigest()}
    scale_tasks = []
    for tid in ("T07", "T08"):
        t = next(x for x in TASKS if x["id"] == tid)
        points = []
        for scale, stage in (("1x", "main"), ("3x", "scale")):
            btr = load_trace(stage, scale, "baseline", tid)
            mtr = load_trace(stage, scale, "meko", tid)
            bj = judge.get(trace_key(stage, scale, "baseline", tid), {})
            mj = judge.get(trace_key(stage, scale, "meko", tid), {})
            points.append({
                "scale": scale, "docs": corpus_stats[scale]["docs"], "corpus_chars": corpus_stats[scale]["chars"],
                "baseline_input_tokens": btr["totals"]["input_tokens"],
                "meko_input_tokens": mtr["totals"]["input_tokens"],
                "input_reduction_pct": pct(btr["totals"]["input_tokens"], mtr["totals"]["input_tokens"]),
                "baseline_total_tokens": btr["totals"]["total_tokens"],
                "meko_total_tokens": mtr["totals"]["total_tokens"],
                "baseline_score_deterministic": scoring.score_answer(t, btr.get("final_answer"))["score"],
                "meko_score_deterministic": scoring.score_answer(t, mtr.get("final_answer"))["score"],
                "baseline_score_judge": bj.get("judge_score"),
                "meko_score_judge": mj.get("judge_score"),
            })
        scale_tasks.append({"task_id": tid, "title": t["title"], "points": points})
    scale_curve = {
        "method": "Same 3-agent pipeline, same model, same temperature. 1x = 14 core docs; "
                  "3x = 42 docs (core + 28 distractor vendor docs). Meko KB contains all 42 "
                  "docs at the time of the 3x runs; retrieval returns the same top-k chunk budget regardless "
                  "of corpus size, so Meko prompt tokens stay ~flat while the full-corpus baseline grows linearly.",
        "tasks": scale_tasks,
    }

    # ---- Meko usage ----
    by_tool = {}
    for e in ledger:
        s = by_tool.setdefault(e["tool"], {"calls": 0, "metered": 0, "total_latency_ms": 0.0, "total_response_bytes": 0})
        s["calls"] += 1
        if e.get("metered") and e.get("ok"):
            s["metered"] += 1
        s["total_latency_ms"] = round(s["total_latency_ms"] + float(e.get("latency_ms") or 0), 1)
        s["total_response_bytes"] += int(e.get("response_bytes") or 0)
    metered_total = sum(v["metered"] for v in by_tool.values())
    metered_entries = [e for e in ledger if e.get("metered") and e.get("ok")]
    breakdown = {"v1_main_and_scale": 0, "v1_probes": 0, "v2_rerun_T06_T09_T10": 0, "v2_design_probes": 0}
    for e in metered_entries:
        unit = str(e.get("unit") or "")
        if unit.startswith("probe:"):
            breakdown["v2_design_probes"] += 1
        elif unit.startswith("probe"):
            breakdown["v1_probes"] += 1
        elif e.get("retrieval_version") == "v2":
            breakdown["v2_rerun_T06_T09_T10"] += 1
        else:
            breakdown["v1_main_and_scale"] += 1
    meko_usage = {
        "datapack_id": "8d0890af-b5c2-4fde-939e-8502f475dd1b",
        "datapack_name": "contextcon-remember-everything",
        "kb_docs_uploaded": len(kb),
        "kb_docs_completed": sum(1 for e in kb if e.get("state") == "completed"),
        "metered_calls_total": metered_total,
        "metered_budget": 250,
        "metered_calls_breakdown": breakdown,
        "v1_snapshot_metered_calls": 173,
        "by_tool": by_tool,
        "note": "metered = context_search / memory_search / memory_add / conversation_add_message / "
                "knowledgebase_search (per Meko usage-quota docs). conversation_create/delete, "
                "track_token_usage, datapack_* and KB uploads are not metered. The ledger includes "
                "v1 probes (12), the v1 10-task benchmark + scale check (161), 8 v2 design probe calls, "
                "and the v2 rerun of T06/T09/T10 (49). Real free-tier allowance is 1,000 per search tool.",
    }

    gt_val = load(RESULTS / "ground_truth_validation.json", {})
    benchmark = {
        "meta": {
            "project": "TokenLedger — Collective Memory & Explainable Decision Traces for Multi-Agent Research Teams",
            "benchmark": TASKS_JSON["benchmark"],
            "as_of": TASKS_JSON["as_of"],
            "run_date": "2026-12-29",
            "runner_model": llm.RUNNER_PLAN[0][1],
            "runner_providers_failover": [p for p, _ in llm.RUNNER_PLAN],
            "runner_temperature": 0.0,
            "judge_model": "openai/gpt-oss-120b (groq; fallback @cf/openai/gpt-oss-120b)",
            "judge_temperature": 0.0,
            "pipeline": ["ScoutAgent", "VerifierAgent", "SynthesizerAgent"],
            "corpus": corpus_stats,
            "baseline_definition": "Every agent turn receives the FULL corpus (all docs for the scale) plus "
                                   "the FULL prior agent conversation history in the same prompt.",
            "meko_definition": "Each agent turn receives only Meko context_search top-ranked chunks plus Meko "
                               "memory_search hits (Verifier reads Scout's memory_add finding; Synthesizer reads "
                               "Scout + Verifier memories including corrections). Each agent runs under its own "
                               "Meko conversation, reports tokens with track_token_usage and writes findings with "
                               "memory_add. Retrieval version: v1 (merged queries: 2 Scout, 2 Verifier, 1 Synthesizer; "
                               "<=8 chunks, <=3 per doc) on T01-T05/T07/T08; v2 entity-split retrieval on "
                               "T06/T09/T10 (rule-based entity detection from KB document titles in the question, "
                               "per-entity aspect queries, named-vendor + policy/changelog chunk pool, per-entity "
                               "round-robin selection <=12 chunks <=6 per doc, memory_search scoped by run_id). "
                               "See ablation_v1_v2 for the exact per-task comparison.",
            "retrieval_version_by_task": {r["id"]: r["meko"].get("retrieval_version", "v1") for r in tasks_out},
        },
        "tasks": tasks_out,
        "aggregate": aggregate,
        "ablation_v1_v2": ablation,
        "scale_curve": scale_curve,
        "judge_agreement": judge_agreement,
        "meko_usage": meko_usage,
        "ground_truth_validation": {
            "ok": gt_val.get("ok"), "checks": gt_val.get("checks"), "failed": gt_val.get("failed"),
            "quotes_checked": gt_val.get("quotes_checked"),
        },
    }
    (RESULTS / "benchmark.json").write_text(json.dumps(benchmark, ensure_ascii=False, indent=2))
    print("wrote results/benchmark.json")
    print(json.dumps({
        "det_mean": aggregate["score_deterministic"],
        "judge_mean": aggregate["score_judge"],
        "input_reduction_of_means_pct": aggregate["input_tokens"]["reduction_of_means_pct"],
        "total_reduction_of_means_pct": aggregate["total_tokens"]["reduction_of_means_pct"],
        "meko_lower_det": aggregate["tasks_meko_lower_det"],
        "judge_disagreements": judge_agreement["disagreements_ge_10pts"],
        "scale": [(s["task_id"], [(p["scale"], p["baseline_input_tokens"], p["meko_input_tokens"], p["input_reduction_pct"]) for p in s["points"]]) for s in scale_tasks],
        "metered_total": metered_total,
        "ablation": [(a["task_id"], a["v1"]["score_deterministic"], a["v1"]["score_judge"],
                      a["v2"]["score_deterministic"], a["v2"]["score_judge"],
                      a["delta"]["input_tokens"]) for a in ablation_tasks],
        "ablation_agg10": {"v1": agg_v1, "v2": agg_v2},
    }, ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
