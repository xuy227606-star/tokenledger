import os, sys, time, json
sys.path.insert(0, "/workspace/tools")
import llm_router as R

for k in ["INFERAFT_API_KEY","NUMES_API_KEY","SYBIL_API_KEY","ENRAI_API_KEY","INFERWAY_API_KEY","ZAI_API_KEY","GROQ_API_KEY","COHERE_API_KEY","REQUESTY_API_KEY","OPENROUTER_API_KEY","GEMINI_API_KEY","CLOD_API_KEY","CF_WORKERS_AI_TOKEN","CF_ACCOUNT_ID"]:
    os.environ.get(k)

msgs = [
 {"role":"system","content":"You are a precise QA assistant. Reply ONLY with valid JSON."},
 {"role":"user","content":"From this text: 'Aether LLM free tier is 2,000,000 input tokens per day and requires no credit card.' Return JSON {\"service\":..., \"daily_input_tokens\":..., \"card_required\":false}."}
]
tests = [("inferaft", None), ("numes", None), ("sybil", None), ("enrai", None), ("inferway", None), ("zai", None), ("groq", None), ("cohere", None), ("requesty", None), ("cf", None)]
for pk, model in tests:
    ok, missing = R.configured(pk)
    if not ok:
        print(pk, "SKIP missing", missing); continue
    models = [model] if model else R.PROVIDERS[pk]["models"][:1]
    try:
        res, attempts = R.try_provider(pk, models, msgs, 300, 0.0, 60.0, False, lambda m: None)
        if res:
            u = res.get("usage", {})
            print(f"{pk:10s} OK {res['latency_s']:5.2f}s model={res['model']} usage={json.dumps(u)[:160]} text={res['text'][:140]!r}")
        else:
            print(f"{pk:10s} FAIL attempts={json.dumps(attempts)[:300]}")
    except Exception as e:
        print(pk, "ERR", str(e)[:200])
