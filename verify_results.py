#!/usr/bin/env python3
"""Self-check for the TokenLedger benchmark: re-verify results/benchmark.json against the raw
traces, recompute every aggregate / percentage, check the Meko quota ledger, re-run the
ground-truth cross-validation and scan the repo for leaked secrets.

Usage: python3 verify_results.py
Exit code 0 = every check passed. Writes results/verification_report.json.
"""
from __future__ import annotations

import json
import os
import re
import statistics
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

from agentlib import corpus, scoring  # noqa: E402

RESULTS = ROOT / "results"
TRACES = RESULTS / "traces"

errors: list[str] = []
checks: list[dict] = []


def check(name: str, ok: bool, detail: str = "") -> None:
    checks.append({"check": name, "ok": bool(ok), "detail": str(detail)[:300]})
    if not ok:
        errors.append(f"{name}: {detail}")


def approx(a, b, tol=0.02):
    return a is not None and b is not None and abs(float(a) - float(b)) <= tol


def pct(before, after):
    return round((before - after) / before * 100.0, 2) if before else 0.0


def main() -> int:
    tasks_json = json.loads((ROOT / "tasks" / "tasks.json").read_text())
    tasks = {t["id"]: t for t in tasks_json["tasks"]}
    bench = json.loads((RESULTS / "benchmark.json").read_text())
    judge = json.loads((RESULTS / "judge_scores.json").read_text())
    ledger = json.loads((RESULTS / "meko_ledger.json").read_text())
    kb = json.loads((RESULTS / "kb_manifest.json").read_text())

    # 0. ground-truth cross-validation re-run
    proc = subprocess.run([sys.executable, str(ROOT / "validate_ground_truth.py")],
                          capture_output=True, text=True)
    check("ground_truth_validation_rerun", proc.returncode == 0, proc.stdout.strip() + proc.stderr.strip()[:200])
    gt_val = json.loads((RESULTS / "ground_truth_validation.json").read_text())
    check("ground_truth_ok", gt_val.get("ok") is True and gt_val.get("failed") == 0,
          f"checks={gt_val.get('checks')} failed={gt_val.get('failed')}")

    # 1. task set
    check("ten_tasks", len(bench["tasks"]) == 10 and [r["id"] for r in bench["tasks"]] == [f"T{i:02d}" for i in range(1, 11)],
          [r["id"] for r in bench["tasks"]])

    # 2. per-task / per-arm re-derive from raw traces
    for row in bench["tasks"]:
        tid = row["id"]
        task = tasks[tid]
        for arm in ("baseline", "meko"):
            rec = row[arm]
            tp = TRACES / f"main__1x__{arm}__{tid}.json"
            check(f"trace_exists[{tid}:{arm}]", tp.exists(), str(tp))
            if not tp.exists():
                continue
            tr = json.loads(tp.read_text())
            det = scoring.score_answer(task, tr.get("final_answer"))["score"]
            check(f"det_score[{tid}:{arm}]", approx(det, rec["score_deterministic"], 0.01),
                  f"stored={rec['score_deterministic']} recomputed={det}")
            check(f"step_count[{tid}:{arm}]", len(tr["steps"]) == 3 and [s["role"] for s in tr["steps"]] == ["scout", "verifier", "synth"],
                  [s["role"] for s in tr["steps"]])
            for fld in ("input_tokens", "output_tokens", "total_tokens", "llm_calls", "latency_ms"):
                check(f"total[{tid}:{arm}:{fld}]", tr["totals"][fld] == rec[fld], f"{tr['totals'][fld]} vs {rec[fld]}")
            for s in tr["steps"]:
                check(f"step_tokens_consistent[{tid}:{arm}:{s['role']}]",
                      s["total_tokens"] == s["input_tokens"] + s["output_tokens"], str(s["total_tokens"]))
            j = judge.get(f"main:1x:{arm}:{tid}", {})
            check(f"judge_present[{tid}:{arm}]", j.get("judge_score") is not None, str(j.get("judge_score")))
            check(f"judge_matches[{tid}:{arm}]", rec["score_judge"] == j.get("judge_score"),
                  f"{rec['score_judge']} vs {j.get('judge_score')}")
            if arm == "meko":
                check(f"meko_metered_consistent[{tid}]",
                      rec["meko_metered_calls"] == tr["totals"].get("meko_metered_calls"),
                      f"{rec['meko_metered_calls']} vs {tr['totals'].get('meko_metered_calls')}")
                check(f"meko_metered_min_10[{tid}]", rec["meko_metered_calls"] >= 10, str(rec["meko_metered_calls"]))
                check(f"retrieval_version[{tid}]", rec.get("retrieval_version") == tr.get("retrieval_version", "v1"),
                      f"{rec.get('retrieval_version')} vs {tr.get('retrieval_version', 'v1')}")
        # per-task reduction recompute
        check(f"reduction_input[{tid}]", approx(row["token_reduction_input_pct"],
              pct(row["baseline"]["input_tokens"], row["meko"]["input_tokens"]), 0.01), row["token_reduction_input_pct"])
        check(f"reduction_total[{tid}]", approx(row["token_reduction_total_pct"],
              pct(row["baseline"]["total_tokens"], row["meko"]["total_tokens"]), 0.01), row["token_reduction_total_pct"])

    # 3. aggregates recompute
    rows = bench["tasks"]
    b = [r["baseline"] for r in rows]
    m = [r["meko"] for r in rows]
    for arm, recs in (("baseline", b), ("meko", m)):
        for fld, path in (("score_deterministic", ("score_deterministic", arm)), ("score_judge", ("score_judge", arm)),
                          ("input_tokens", ("input_tokens", arm)), ("output_tokens", ("output_tokens", arm)),
                          ("total_tokens", ("total_tokens", arm)), ("latency_ms", ("latency_ms", arm)),
                          ("llm_calls", ("llm_calls", arm))):
            vals = [r[fld] for r in recs]
            agg = bench["aggregate"][path[0]][path[1]]
            check(f"agg_mean[{path[0]}:{arm}]", approx(agg["mean"], statistics.mean(vals), 0.02), f"{agg['mean']} vs {statistics.mean(vals):.2f}")
            check(f"agg_median[{path[0]}:{arm}]", approx(agg["median"], statistics.median(vals), 0.02), f"{agg['median']} vs {statistics.median(vals):.2f}")
            check(f"agg_min[{path[0]}:{arm}]", approx(agg["min"], min(vals), 0.02), f"{agg['min']} vs {min(vals)}")
            check(f"agg_max[{path[0]}:{arm}]", approx(agg["max"], max(vals), 0.02), f"{agg['max']} vs {max(vals)}")
    agg = bench["aggregate"]
    check("agg_input_reduction_means", approx(agg["input_tokens"]["reduction_of_means_pct"],
          pct(statistics.mean(r["input_tokens"] for r in b), statistics.mean(r["input_tokens"] for r in m)), 0.02),
          agg["input_tokens"]["reduction_of_means_pct"])
    check("agg_input_reduction_totals", approx(agg["input_tokens"]["reduction_of_totals_pct"],
          pct(sum(r["input_tokens"] for r in b), sum(r["input_tokens"] for r in m)), 0.02),
          agg["input_tokens"]["reduction_of_totals_pct"])
    check("agg_total_reduction_means", approx(agg["total_tokens"]["reduction_of_means_pct"],
          pct(statistics.mean(r["total_tokens"] for r in b), statistics.mean(r["total_tokens"] for r in m)), 0.02),
          agg["total_tokens"]["reduction_of_means_pct"])
    check("meko_lower_list", agg["tasks_meko_lower_det"] == [r["id"] for r in rows if r["meko"]["score_deterministic"] < r["baseline"]["score_deterministic"]],
          agg["tasks_meko_lower_det"])

    # 4. scale curve recompute
    for st in bench["scale_curve"]["tasks"]:
        tid = st["task_id"]
        for p in st["points"]:
            stage = "main" if p["scale"] == "1x" else "scale"
            btr = json.loads((TRACES / f"{stage}__{p['scale']}__baseline__{tid}.json").read_text())
            mtr = json.loads((TRACES / f"{stage}__{p['scale']}__meko__{tid}.json").read_text())
            check(f"scale_baseline_tokens[{tid}:{p['scale']}]", p["baseline_input_tokens"] == btr["totals"]["input_tokens"], p["baseline_input_tokens"])
            check(f"scale_meko_tokens[{tid}:{p['scale']}]", p["meko_input_tokens"] == mtr["totals"]["input_tokens"], p["meko_input_tokens"])
            check(f"scale_reduction[{tid}:{p['scale']}]", approx(p["input_reduction_pct"], pct(p["baseline_input_tokens"], p["meko_input_tokens"]), 0.02), p["input_reduction_pct"])
            check(f"scale_docs[{tid}:{p['scale']}]", p["docs"] == len(corpus.docs_for_scale(p["scale"])), p["docs"])
            bdet = scoring.score_answer(tasks[tid], btr.get("final_answer"))["score"]
            mdet = scoring.score_answer(tasks[tid], mtr.get("final_answer"))["score"]
            check(f"scale_scores[{tid}:{p['scale']}]", p["baseline_score_deterministic"] == bdet and p["meko_score_deterministic"] == mdet,
                  f"{p['baseline_score_deterministic']}/{p['meko_score_deterministic']} vs {bdet}/{mdet}")

    # 5. judge scores integrity
    check("judge_entries_24", len(judge) == 24, len(judge))
    for k, v in judge.items():
        check(f"judge_range[{k}]", isinstance(v.get("judge_score"), int) and 0 <= v["judge_score"] <= 100, v.get("judge_score"))

    # 5b. v1 -> v2 ablation integrity (zero cherry-picking: re-derive from the frozen v1 snapshot)
    v1b_path = RESULTS / "v1_benchmark.json"
    v1s_path = RESULTS / "v1_snapshots" / "benchmark.json"
    check("v1_benchmark_snapshot_exists", v1b_path.exists(), str(v1b_path))
    if v1b_path.exists() and v1s_path.exists():
        check("v1_benchmark_snapshot_identical",
              v1b_path.read_bytes() == v1s_path.read_bytes(), "v1_benchmark.json differs from v1_snapshots/benchmark.json")
    abl = bench.get("ablation_v1_v2") or {}
    abl_tasks = abl.get("tasks") or []
    check("ablation_present", bool(abl) and len(abl_tasks) == 3 and
          [a["task_id"] for a in abl_tasks] == ["T06", "T09", "T10"], [a.get("task_id") for a in abl_tasks])
    v1_judge = json.loads((RESULTS / "v1_snapshots" / "judge_scores.json").read_text()) \
        if (RESULTS / "v1_snapshots" / "judge_scores.json").exists() else {}
    for a in abl_tasks:
        tid = a["task_id"]
        t = tasks[tid]
        v1_tr_p = RESULTS / "v1_snapshots" / "traces" / f"main__1x__meko__{tid}.json"
        v2_tr_p = TRACES / f"main__1x__meko__{tid}.json"
        check(f"ablation_trace_files[{tid}]", v1_tr_p.exists() and v2_tr_p.exists(), f"{v1_tr_p} / {v2_tr_p}")
        if not (v1_tr_p.exists() and v2_tr_p.exists()):
            continue
        v1_tr = json.loads(v1_tr_p.read_text())
        v2_tr = json.loads(v2_tr_p.read_text())
        v1_det = scoring.score_answer(t, v1_tr.get("final_answer"))["score"]
        v2_det = scoring.score_answer(t, v2_tr.get("final_answer"))["score"]
        v1_j = v1_judge.get(f"main:1x:meko:{tid}", {})
        v2_j = judge.get(f"main:1x:meko:{tid}", {})
        check(f"ablation_v1_det[{tid}]", approx(a["v1"]["score_deterministic"], v1_det, 0.01), f"{a['v1']['score_deterministic']} vs {v1_det}")
        check(f"ablation_v2_det[{tid}]", approx(a["v2"]["score_deterministic"], v2_det, 0.01), f"{a['v2']['score_deterministic']} vs {v2_det}")
        check(f"ablation_v1_in[{tid}]", a["v1"]["input_tokens"] == v1_tr["totals"]["input_tokens"], a["v1"]["input_tokens"])
        check(f"ablation_v2_in[{tid}]", a["v2"]["input_tokens"] == v2_tr["totals"]["input_tokens"], a["v2"]["input_tokens"])
        check(f"ablation_v1_total[{tid}]", a["v1"]["total_tokens"] == v1_tr["totals"]["total_tokens"], a["v1"]["total_tokens"])
        check(f"ablation_v2_total[{tid}]", a["v2"]["total_tokens"] == v2_tr["totals"]["total_tokens"], a["v2"]["total_tokens"])
        check(f"ablation_v1_judge[{tid}]", a["v1"]["score_judge"] == v1_j.get("judge_score"), f"{a['v1']['score_judge']} vs {v1_j.get('judge_score')}")
        check(f"ablation_v2_judge[{tid}]", a["v2"]["score_judge"] == v2_j.get("judge_score"), f"{a['v2']['score_judge']} vs {v2_j.get('judge_score')}")
        check(f"ablation_delta_in[{tid}]", a["delta"]["input_tokens"] == a["v2"]["input_tokens"] - a["v1"]["input_tokens"], a["delta"]["input_tokens"])
        check(f"ablation_delta_total[{tid}]", a["delta"]["total_tokens"] == a["v2"]["total_tokens"] - a["v1"]["total_tokens"], a["delta"]["total_tokens"])
        check(f"ablation_delta_det[{tid}]", approx(a["delta"]["score_deterministic"], round(v2_det - v1_det, 1), 0.01), a["delta"]["score_deterministic"])
        check(f"ablation_v2_is_v2[{tid}]", v2_tr.get("retrieval_version") == "v2", v2_tr.get("retrieval_version"))
        check(f"ablation_v1_is_v1[{tid}]", v1_tr.get("retrieval_version", "v1") == "v1", v1_tr.get("retrieval_version"))
    agg10 = abl.get("aggregate_10_tasks") or {}
    if agg10.get("v1") and agg10.get("v2"):
        for key, field in (("input_tokens_mean", "input_tokens"), ("total_tokens_mean", "total_tokens"),
                           ("score_deterministic_mean", "score_deterministic")):
            check(f"ablation_agg_delta[{key}]", approx(agg10["delta"][key], round(agg10["v2"][key] - agg10["v1"][key], 2), 0.01),
                  agg10["delta"].get(key))
        check("ablation_agg_v2_matches_aggregate",
              approx(agg10["v2"]["score_deterministic_mean"], bench["aggregate"]["score_deterministic"]["meko"]["mean"], 0.02) and
              approx(agg10["v2"]["input_tokens_mean"], bench["aggregate"]["input_tokens"]["meko"]["mean"], 0.02), agg10["v2"])

    # 6. Meko quota ledger
    metered = sum(1 for e in ledger if e.get("metered") and e.get("ok"))
    check("ledger_metered_matches_summary", metered == bench["meko_usage"]["metered_calls_total"], f"{metered} vs {bench['meko_usage']['metered_calls_total']}")
    budget = bench["meko_usage"].get("metered_budget", 180)
    check("meko_budget_respected", metered <= budget, f"metered={metered} budget={budget}")
    check("meko_budget_within_plan_ceiling", budget <= 250, f"budget={budget} plan_ceiling=250")
    check("kb_42_docs_completed", sum(1 for e in kb if e.get("state") == "completed") == 42 and len(kb) == 42,
          f"{sum(1 for e in kb if e.get('state') == 'completed')}/{len(kb)}")
    check("kb_sha256_manifest", all(len(e.get("sha256", "")) == 64 for e in kb), "sha256 present for all docs")

    # 6b. audit artifact stored in Meko
    check("audit_md_exists", (RESULTS / "AUDIT.md").exists(), "results/AUDIT.md missing")
    art = json.loads((RESULTS / "artifact_record.json").read_text()) if (RESULTS / "artifact_record.json").exists() else {}
    check("artifact_record_exists", bool(art.get("artifacts")), "results/artifact_record.json missing")
    if art.get("artifacts"):
        hashes = [(a.get("put_payload") or {}).get("content_hash") for a in art["artifacts"]]
        check("artifact_hashes_hex64", all(isinstance(h, str) and len(h) == 64 for h in hashes), hashes)
        check("artifact_get_verified", bool(art.get("artifact_get_verified")), str(art.get("artifact_get_verified"))[:80])

    # 7. secret scan (environment values + known key patterns)
    env_names = ["MEKO_API_KEY", "SYBIL_API_KEY", "GROQ_API_KEY", "ENRAI_API_KEY", "NUMES_API_KEY",
                 "INFERAFT_API_KEY", "ZAI_API_KEY", "OPENROUTER_API_KEY", "GEMINI_API_KEY", "CLOD_API_KEY",
                 "COHERE_API_KEY", "PUBLICAI_API_KEY", "DAHL_API_KEY", "REQUESTY_API_KEY", "INFERWAY_API_KEY",
                 "CF_WORKERS_AI_TOKEN"]
    secret_values = []
    for n in env_names:
        v = os.environ.get(n)
        if v and len(v) >= 12:
            secret_values.append(v)
    patterns = [r"mko_tkn_[A-Za-z0-9]{6,}", r"gsk_[A-Za-z0-9]{10,}", r"sk-[A-Za-z0-9]{16,}",
                r"AIza[0-9A-Za-z_\-]{20,}", r"ghp_[A-Za-z0-9]{20,}", r"Bearer\s+[A-Za-z0-9_\-\.]{12,}"]
    hits = []
    scanned = 0
    for path in ROOT.rglob("*"):
        if not path.is_file():
            continue
        rel = path.relative_to(ROOT)
        if any(part in (".git", "__pycache__") for part in rel.parts):
            continue
        if path.suffix.lower() in (".png", ".jpg", ".pdf", ".pyc", ".zip", ".gz"):
            continue
        try:
            text = path.read_text(errors="ignore")
        except Exception:
            continue
        scanned += 1
        for sv in secret_values:
            if sv[:20] in text or sv in text:
                hits.append(f"{rel}: env secret value")
        for pat in patterns:
            for mm in re.finditer(pat, text):
                hits.append(f"{rel}: pattern {pat} -> {mm.group(0)[:12]}...")
    check("secret_scan_clean", len(hits) == 0, f"scanned={scanned} files; hits={hits[:10]}")
    check("no_env_file_in_repo", not any(p.name == ".env" for p in ROOT.rglob(".env")), ".env present")
    check("gitignore_exists", (ROOT / ".gitignore").exists(), ".gitignore missing")
    if (ROOT / ".gitignore").exists():
        gi = (ROOT / ".gitignore").read_text()
        check("gitignore_covers_env", ".env" in gi, gi[:120])
    # also run the workspace secret_scan.py if available
    ws_scan = Path("/workspace/tools/secret_scan.py")
    if ws_scan.exists():
        p2 = subprocess.run([sys.executable, str(ws_scan), str(ROOT)], capture_output=True, text=True)
        check("workspace_secret_scan", p2.returncode == 0, (p2.stdout + p2.stderr)[:200])

    report = {"ok": len(errors) == 0, "checks": len(checks), "failed": len(errors),
              "errors": errors[:40], "checks_detail": checks}
    (RESULTS / "verification_report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2))
    print(json.dumps({"ok": report["ok"], "checks": report["checks"], "failed": report["failed"],
                      "errors": errors[:20]}, ensure_ascii=False, indent=1))
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
