"""Thin wrapper around /workspace/tools/llm_router.py for the TokenLedger benchmark.

- Runner model: DeepSeek V4.1 Flash, served by sybil (primary) → enrai (fallback) → numes
  (fallback). All three serve the same model family, so the two benchmark arms stay
  apples-to-apples (same model, temperature 0).
- Judge model: openai/gpt-oss-120b served by groq (primary) → Cloudflare Workers AI (fallback) —
  a different model family and provider from the runner.
- API keys are read from the process environment by name (injected by the vault at runtime);
  they are never written to disk.
- Calls are paced per provider (sybil: 10 req/min → 6.2 s spacing) and the last-call timestamp is
  persisted so resumable runs keep respecting the rate limit.
"""
from __future__ import annotations

import json
import os
import sys
import time
from pathlib import Path

TOOLS_DIR = "/workspace/tools"
if TOOLS_DIR not in sys.path:
    sys.path.insert(0, TOOLS_DIR)

import llm_router as R  # noqa: E402

# Sybil's DeepSeek-V4.1-Flash-1214 is a thinking-capable endpoint: by default it can spend its
# whole max_tokens budget on a hidden reasoning trace and return empty content. The provider
# accepts chat_template_kwargs.thinking=false, which disables the hidden reasoning trace and
# yields fast, deterministic, parseable JSON (verified 2026-12-29 on the T04 verifier prompt:
# thinking=false -> 1.2 s, 212 completion tokens, valid JSON vs default -> 5.3 s, 800 tokens of
# reasoning and empty content). The same switch is used for both benchmark arms.
R.PROVIDERS["sybil"]["extra_body"] = {"chat_template_kwargs": {"thinking": False}}
# Groq's gpt-oss-120b is also a reasoning model; reasoning_effort=low keeps the judge's hidden
# reasoning short so the JSON verdict fits in max_tokens (verified 2026-12-29).
R.PROVIDERS["groq"]["extra_body"] = {"reasoning_effort": "low"}

ROOT = Path(__file__).resolve().parent.parent
PACING_FILE = ROOT / "results" / "llm_pacing.json"

# Touch the env vars by name so the vault injects them into this process.
for _k in ("SYBIL_API_KEY", "ENRAI_API_KEY", "NUMES_API_KEY", "GROQ_API_KEY",
           "CF_WORKERS_AI_TOKEN", "CF_ACCOUNT_ID"):
    os.environ.get(_k)

RUNNER_PLAN = [
    ("sybil", "deepseek-ai/DeepSeek-V4.1-Flash-1214"),
    ("enrai", "DeepSeek V4.1 Flash"),
    ("numes", "deepseek/deepseek-v4.1-flash:free"),
]
JUDGE_PLAN = [
    ("groq", "openai/gpt-oss-120b"),
    ("cf", "@cf/openai/gpt-oss-120b"),
]

MIN_INTERVAL_S = {"sybil": 6.2, "enrai": 4.4, "numes": 1.0, "groq": 1.0, "cf": 1.0}
TRANSIENT = {408, 409, 425, 429, 500, 502, 503, 504}


def _load_pacing() -> dict:
    if PACING_FILE.exists():
        try:
            return json.loads(PACING_FILE.read_text())
        except Exception:
            return {}
    return {}


def _save_pacing(d: dict) -> None:
    PACING_FILE.parent.mkdir(parents=True, exist_ok=True)
    PACING_FILE.write_text(json.dumps(d))


def _pace(provider: str) -> None:
    pacing = _load_pacing()
    last = float(pacing.get(provider, 0))
    gap = float(MIN_INTERVAL_S.get(provider, 1.0))
    wait = last + gap - time.time()
    if wait > 0:
        time.sleep(wait)
    pacing[provider] = time.time()
    _save_pacing(pacing)


def _normalize_usage(usage: dict) -> tuple[int, int, int]:
    """Return (input_tokens, output_tokens, total_tokens) from provider usage payloads."""
    usage = usage or {}
    inp = usage.get("prompt_tokens")
    if inp is None:
        inp = usage.get("input_tokens")
    if inp is None:
        inp = usage.get("promptTokenCount")
    out = usage.get("completion_tokens")
    if out is None:
        out = usage.get("output_tokens")
    if out is None:
        out = usage.get("candidatesTokenCount")
    tot = usage.get("total_tokens")
    if tot is None:
        tot = usage.get("totalTokenCount")
    inp = int(inp or 0)
    out = int(out or 0)
    tot = int(tot or (inp + out))
    return inp, out, tot


def call_llm(plan: list[tuple[str, str]], messages: list[dict], max_tokens: int = 1200,
             temperature: float = 0.0, timeout: float = 120.0) -> dict:
    """Call the first healthy provider/model in `plan`. Returns a result dict (never raises)."""
    attempts: list[dict] = []
    for provider, model in plan:
        ok, missing = R.configured(provider)
        if not ok:
            attempts.append({"provider": provider, "model": model, "ok": False,
                             "error": f"not configured: {missing}"})
            continue
        for attempt_no in (1, 2):
            _pace(provider)
            t0 = time.time()
            try:
                res = R.call_provider(provider, model, messages, max_tokens, temperature, timeout)
                latency_ms = round((time.time() - t0) * 1000, 1)
                inp, out, tot = _normalize_usage(res.get("usage") or {})
                return {
                    "ok": True,
                    "provider": provider,
                    "model": res.get("model") or model,
                    "requested_model": model,
                    "text": res.get("text") or "",
                    "input_tokens": inp,
                    "output_tokens": out,
                    "total_tokens": tot,
                    "usage_raw": res.get("usage") or {},
                    "reasoning_chars": len(res.get("reasoning") or ""),
                    "latency_ms": latency_ms,
                    "attempts": attempts,
                    "finish_reason": res.get("finish_reason"),
                }
            except Exception as exc:  # noqa: BLE001
                latency_ms = round((time.time() - t0) * 1000, 1)
                kenv = R.PROVIDERS[provider].get("key_env")
                secret = os.environ.get(kenv, "") if kenv else ""
                status, msg = R._error_details(exc, [secret])  # noqa: SLF001
                attempts.append({"provider": provider, "model": model, "ok": False,
                                 "status": status, "error": msg[:300], "latency_ms": latency_ms})
                transient = (status is None) or (status in TRANSIENT)
                if not transient or attempt_no == 2:
                    break
                time.sleep(2.0)
    return {"ok": False, "text": "", "input_tokens": 0, "output_tokens": 0, "total_tokens": 0,
            "latency_ms": 0, "attempts": attempts, "error": "all providers in plan failed"}


def extract_json(text: str):
    """Best-effort extraction of the first JSON object from model text."""
    if not text:
        return None
    t = text.strip()
    if t.startswith("```"):
        # strip a leading code fence (```json ... ```)
        first_nl = t.find("\n")
        if first_nl != -1:
            t = t[first_nl + 1:]
        if t.rstrip().endswith("```"):
            t = t.rstrip()[:-3]
        t = t.strip()
    dec = json.JSONDecoder()
    idx = t.find("{")
    while idx != -1:
        try:
            obj, _end = dec.raw_decode(t[idx:])
            if isinstance(obj, dict):
                return obj
        except json.JSONDecodeError:
            pass
        idx = t.find("{", idx + 1)
    return None
