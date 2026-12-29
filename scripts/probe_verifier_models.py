import json, os, sys, time
sys.path.insert(0, ".")
from agentlib import llm, prompts
sys.path.insert(0, "/workspace/tools")
import llm_router as R
tr=json.load(open('results/traces/main__1x__meko__T01.json'))
t=json.load(open('tasks/tasks.json'))['tasks'][0]
v=tr['meko']['verifier']
def cblock(chunks): return "\n\n".join(f"[{i+1}] doc={c['doc']} | relevance={c['score']:.3f}\n{c['text']}" for i,c in enumerate(chunks))
memb="\n\n".join(f"[M{i+1}] score={h.get('score')} id={h.get('memory_id')}\n{h['memory']}" for i,h in enumerate(v['memory_hits']))
user=prompts.meko_verifier(t, memb, cblock(v['chunks']))
msgs=[{"role":"system","content":prompts.VERIFIER_SYS},{"role":"user","content":user}]
print("prompt chars", len(user)+len(prompts.VERIFIER_SYS))
for pk, model in [("sybil", "deepseek-ai/DeepSeek-V4.1-Flash-1214"), ("enrai", "DeepSeek V4.1 Flash"), ("zai", "glm-4.7-flash"), ("numes", "deepseek/deepseek-v4.1-flash:free")]:
    ok, missing = R.configured(pk)
    if not ok: print(pk, "missing", missing); continue
    t0=time.time()
    try:
        res=R.call_provider(pk, model, msgs, 1500, 0.0, 120.0)
        dt=time.time()-t0
        u=res.get("usage") or {}
        parsed=llm.extract_json(res["text"])
        print(f"== {pk} {res.get('model')} {dt:.1f}s text_len={len(res['text'])} parsed={parsed is not None}")
        print("   usage:", json.dumps(u)[:300])
        print("   reasoning:", (res.get('reasoning') or '')[:200].replace('\n',' '))
        print("   text head:", res['text'][:200].replace('\n',' '))
    except Exception as e:
        print("==",pk,"ERR",str(e)[:200])
    time.sleep(1)
