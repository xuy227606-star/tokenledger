#!/usr/bin/env python3
"""Second, independent LLM-judge scoring pass (different model family from the runner).

Runner model : DeepSeek V4.1 Flash (sybil / enrai / numes)
Judge model  : openai/gpt-oss-120b via groq (fallback: Cloudflare Workers AI gpt-oss-120b)

For every stored trace (main 10 tasks × 2 arms + scale-curve 2 tasks × 2 arms) the judge sees the
task question, the verified ground-truth JSON (validated by validate_ground_truth.py) and the
candidate's final answer JSON, and returns {"score": 0-100, "verdict_correct": bool, "notes": str}.
Results are stored in results/judge_scores.json keyed by "<stage>:<scale>:<arm>:<task>".
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

from agentlib import llm, prompts  # noqa: E402

RESULTS = ROOT / "results"
TRACES = RESULTS / "traces"
OUT = RESULTS / "judge_scores.json"
TASKS = {t["id"]: t for t in json.loads((ROOT / "tasks" / "tasks.json").read_text())["tasks"]}


def trace_id(path: Path) -> str:
    return path.stem.replace("__", ":")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--keys", default=None,
                    help="comma-separated trace keys to judge, e.g. main:1x:meko:T06,...")
    ap.add_argument("--force", action="store_true", help="re-judge keys that already have a score")
    args = ap.parse_args()
    only = {k.strip() for k in args.keys.split(",") if k.strip()} if args.keys else None

    scores = json.loads(OUT.read_text()) if OUT.exists() else {}
    paths = sorted(TRACES.glob("*.json"))
    for p in paths:
        tid_key = trace_id(p)
        if only is not None and tid_key not in only:
            continue
        if not args.force and tid_key in scores and scores[tid_key].get("judge_score") is not None:
            continue
        tr = json.loads(p.read_text())
        task = TASKS[tr["task_id"]]
        candidate = tr.get("final_answer")
        if candidate is None:
            scores[tid_key] = {"judge_score": 0, "verdict_correct": False,
                               "notes": "candidate final answer was not valid JSON (deterministic score 0)",
                               "skipped": True}
            OUT.write_text(json.dumps(scores, ensure_ascii=False, indent=2))
            continue
        user = prompts.judge_user(task, task["ground_truth"], candidate)
        msgs = [{"role": "system", "content": prompts.JUDGE_SYS}, {"role": "user", "content": user}]
        res = llm.call_llm(llm.JUDGE_PLAN, msgs, max_tokens=500, temperature=0.0, timeout=120.0)
        if not res.get("ok"):
            print("judge call failed for", tid_key, res.get("attempts"))
            continue
        parsed = llm.extract_json(res.get("text") or "") or {}
        try:
            js = int(round(float(parsed.get("score"))))
        except Exception:
            js = None
            # one repair attempt
            msgs2 = msgs + [{"role": "assistant", "content": res.get("text") or ""},
                            {"role": "user", "content": "Return ONLY JSON: {\"score\": <integer 0-100>, \"verdict_correct\": <true|false>, \"notes\": \"...\"}"}]
            res2 = llm.call_llm(llm.JUDGE_PLAN, msgs2, max_tokens=500, temperature=0.0, timeout=120.0)
            parsed = llm.extract_json(res2.get("text") or "") or {}
            try:
                js = int(round(float(parsed.get("score"))))
            except Exception:
                js = None
        scores[tid_key] = {
            "judge_score": js,
            "verdict_correct": parsed.get("verdict_correct"),
            "notes": str(parsed.get("notes") or "")[:400],
            "provider": res.get("provider"),
            "model": res.get("model"),
            "input_tokens": res.get("input_tokens"),
            "output_tokens": res.get("output_tokens"),
            "latency_ms": res.get("latency_ms"),
        }
        OUT.write_text(json.dumps(scores, ensure_ascii=False, indent=2))
        print(f"{time.strftime('%H:%M:%S')} {tid_key}: judge_score={js} notes={str(parsed.get('notes'))[:90]}")
    print(json.dumps({"total_judged": len([v for v in scores.values() if v.get('judge_score') is not None]),
                      "files": len(paths)}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
