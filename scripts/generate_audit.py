#!/usr/bin/env python3
"""Generate results/AUDIT.md — the final markdown audit artifact stored in Meko via artifact_put."""
from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
R = ROOT / "results"


def main() -> int:
    b = json.loads((R / "benchmark.json").read_text())
    v = json.loads((R / "verification_report.json").read_text())
    A = b["aggregate"]
    L = []
    L.append("# TokenLedger — ContextCon 2026 Audit Artifact\n")
    L.append(f"- Generated: {b['meta']['run_date']} · as of {b['meta']['as_of']}")
    L.append(f"- Datapack: `{b['meko_usage']['datapack_name']}` (`{b['meko_usage']['datapack_id']}`)")
    L.append(f"- Runner: {b['meta']['runner_model']} (temp 0) · Judge: {b['meta']['judge_model']} (temp 0)")
    L.append(f"- Corpus: 14 core docs ({b['meta']['corpus']['1x']['chars']} chars incl. headers) + 28 distractor docs (3x scale = {b['meta']['corpus']['3x']['chars']} chars)")
    L.append("")
    L.append("## Headline results (10 tasks, Baseline vs Meko-backed)\n")
    L.append("| Metric | Baseline | Meko | Δ |")
    L.append("|---|---|---|---|")
    L.append(f"| Input tokens / task (mean) | {A['input_tokens']['baseline']['mean']:,.1f} | {A['input_tokens']['meko']['mean']:,.1f} | −{A['input_tokens']['reduction_of_means_pct']}% |")
    L.append(f"| Total tokens / task (mean) | {A['total_tokens']['baseline']['mean']:,.1f} | {A['total_tokens']['meko']['mean']:,.1f} | −{A['total_tokens']['reduction_of_means_pct']}% |")
    L.append(f"| Deterministic rubric (mean / median / min) | {A['score_deterministic']['baseline']['mean']} / {A['score_deterministic']['baseline']['median']} / {A['score_deterministic']['baseline']['min']} | {A['score_deterministic']['meko']['mean']} / {A['score_deterministic']['meko']['median']} / {A['score_deterministic']['meko']['min']} | Meko lower on {', '.join(A['tasks_meko_lower_det'])} |")
    L.append(f"| Independent judge (mean / median / min) | {A['score_judge']['baseline']['mean']} / {A['score_judge']['baseline']['median']} / {A['score_judge']['baseline']['min']} | {A['score_judge']['meko']['mean']} / {A['score_judge']['meko']['median']} / {A['score_judge']['meko']['min']} | Meko lower on {', '.join(A['tasks_meko_lower_judge']) or 'none'} |")
    L.append(f"| LLM calls / task | {A['llm_calls']['baseline']['mean']} | {A['llm_calls']['meko']['mean']} | 0 |")
    L.append(f"| LLM latency ms / task (mean) | {A['latency_ms']['baseline']['mean']} | {A['latency_ms']['meko']['mean']} | Meko MCP overhead {A['meko_overhead']['mean_overhead_ms_per_task']} ms/task |")
    L.append("")
    L.append("## Per-task table\n")
    L.append("| Task | Baseline in | Meko in | Input Δ | Baseline rubric | Meko rubric | Baseline judge | Meko judge |")
    L.append("|---|---|---|---|---|---|---|---|")
    for t in b["tasks"]:
        L.append(f"| {t['id']} {t['title']} | {t['baseline']['input_tokens']:,} | {t['meko']['input_tokens']:,} | −{t['token_reduction_input_pct']}% | {t['baseline']['score_deterministic']} | {t['meko']['score_deterministic']} | {t['baseline']['score_judge']} | {t['meko']['score_judge']} |")
    L.append("")
    L.append("## v1 → v2 ablation (per-entity split retrieval on T06 / T09 / T10)\n")
    ab = b.get("ablation_v1_v2") or {}
    if ab.get("tasks"):
        L.append("| Task | v1 input | v2 input | Δ input | v1 total | v2 total | rubric (v1 → v2) | judge (v1 → v2) | v1 metered | v2 metered |")
        L.append("|---|---|---|---|---|---|---|---|---|---|")
        for a in ab["tasks"]:
            v1, v2, d = a["v1"], a["v2"], a["delta"]
            L.append(f"| {a['task_id']} | {v1['input_tokens']:,} | {v2['input_tokens']:,} | {d['input_tokens']:+,} ({d['input_tokens_change_pct']:+.2f}%) | "
                     f"{v1['total_tokens']:,} | {v2['total_tokens']:,} | {v1['score_deterministic']} → {v2['score_deterministic']} | "
                     f"{v1['score_judge']} → {v2['score_judge']} | {v1['meko_metered_calls']} | {v2['meko_metered_calls']} |")
        agg = (ab.get("aggregate_10_tasks") or {})
        if agg.get("v1") and agg.get("v2"):
            a1, a2, dd = agg["v1"], agg["v2"], agg["delta"]
            L.append("")
            L.append(f"- 10-task aggregate: rubric mean {a1['score_deterministic_mean']} → {a2['score_deterministic_mean']} (Δ {dd['score_deterministic_mean']:+.2f}) · "
                     f"judge mean {a1['score_judge_mean']} → {a2['score_judge_mean']} (Δ {dd['score_judge_mean']:+.2f}) · "
                     f"input tokens mean {a1['input_tokens_mean']:,.1f} → {a2['input_tokens_mean']:,.1f} (Δ {dd['input_tokens_mean']:+.2f}) · "
                     f"total tokens mean {a1['total_tokens_mean']:,.1f} → {a2['total_tokens_mean']:,.1f} (Δ {dd['total_tokens_mean']:+.2f}) · "
                     f"main-benchmark metered calls {a1['meko_metered_calls_sum']} → {a2['meko_metered_calls_sum']}")
        L.append(f"- v1 snapshot: `results/v1_snapshots/` · `results/v1_benchmark.json` (v1 was never overwritten; only the live v2 traces of T06/T09/T10 were updated)")
    L.append("")
    L.append("## Scale curve (1x vs 3x corpus)\n")
    for st in b["scale_curve"]["tasks"]:
        for p in st["points"]:
            L.append(f"- {st['task_id']} @ {p['scale']} ({p['docs']} docs): baseline {p['baseline_input_tokens']:,} → meko {p['meko_input_tokens']:,} input tokens (−{p['input_reduction_pct']}%) · rubric {p['baseline_score_deterministic']} → {p['meko_score_deterministic']} · judge {p['baseline_score_judge']} → {p['meko_score_judge']}")
    L.append("")
    L.append("## Collective learning (memory reuse & corrections)\n")
    c = A["collective_learning"]
    L.append(f"- Scout memory reused by Verifier: {c['tasks_scout_memory_reused_by_verifier']}/10")
    L.append(f"- Verifier memory (verified answer + corrections) reused by Synthesizer: {c['tasks_verifier_memory_reused_by_synthesizer']}/10")
    L.append(f"- Corrections emitted: {c['total_corrections']} ({c['total_factual_corrections']} factual) in tasks: {', '.join(f'{k}×{v}' for k, v in c['factual_corrections_by_task'].items())}")
    L.append("")
    L.append("## Verification & quota\n")
    L.append(f"- Ground-truth cross-validation: {b['ground_truth_validation']['checks']} checks, {b['ground_truth_validation']['failed']} failed, {b['ground_truth_validation']['quotes_checked']} quotes verified verbatim")
    L.append(f"- verify_results.py: {v['checks']} checks, {v['failed']} failed (ok={v['ok']})")
    L.append(f"- Meko metered calls: {b['meko_usage']['metered_calls_total']} / budget {b['meko_usage']['metered_budget']} (by tool: " + ", ".join(f"{k} {val['calls']}" for k, val in b["meko_usage"]["by_tool"].items()) + ")")
    brk = b['meko_usage'].get('metered_calls_breakdown') or {}
    if brk:
        L.append("- Metered breakdown: " + " · ".join(f"{k} {v}" for k, v in brk.items()) + " (real free-tier allowance: 1,000 per search tool)")
    L.append(f"- KB docs: {b['meko_usage']['kb_docs_completed']}/{b['meko_usage']['kb_docs_uploaded']} indexed")
    L.append(f"- Judge agreement: mean |Δ| {b['judge_agreement']['mean_abs_difference']} · Pearson r {b['judge_agreement']['pearson_r']} · disagreements ≥10 pts: " + ("; ".join(f"{d['task_id']} {d['arm']} ({d['deterministic']} vs {d['judge']})" for d in b["judge_agreement"]["disagreements_ge_10pts"]) or "none"))
    L.append("")
    L.append("## Honest limitations\n")
    L.append(f"- One Meko task is below Baseline after v2: {', '.join(A['tasks_meko_lower_det']) or 'none'} (rubric min {A['score_deterministic']['meko']['min']}, judge min {A['score_judge']['meko']['min']}). T10's remaining gap is one missing fact (northstar_free_minutes null) because the Northstar 'Free tier' chunk was not retrieved; the model said so instead of copying a placeholder.")
    for note in (ab.get("honest_notes") or []):
        L.append(f"- {note}")
    L.append(f"- Output tokens are higher in the Meko arm on average ({A['output_tokens']['meko']['mean']} vs {A['output_tokens']['baseline']['mean']}); T01's Meko run is the legacy outlier (executed before hidden-thinking was disabled on the Sybil endpoint).")
    L.append(f"- Meko MCP overhead is reported separately from LLM latency ({A['meko_overhead']['mean_overhead_ms_per_task']} ms/task, {A['meko_overhead']['total_meko_tool_calls_main_benchmark']} tool calls over 10 tasks).")
    L.append("- Corpus is synthetic (fictional vendors); no private data was sent to any model or Meko.")
    (R / "AUDIT.md").write_text("\n".join(L) + "\n")
    print("wrote results/AUDIT.md", len("\n".join(L)), "chars")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
