import json, os, re, sys, time
sys.path.insert(0, ".")
from agentlib import llm, prompts
sys.path.insert(0, "/workspace/tools")
import llm_router as R

tasks=json.load(open('tasks/tasks.json'))['tasks']; t=tasks[0]
def sec(fn, heading):
    txt=open('corpus/'+fn).read()
    m=re.search(r'^##\s+'+re.escape(heading)+r'\s*$', txt, re.M)
    if not m: return ""
    rest=txt[m.end():]; n=re.search(r'^##\s+', rest, re.M)
    return (heading+"\n"+rest[:n.start() if n else len(rest)]).strip()
chunks=[
 ("doc-14-atlas-procurement-policy.md", 0.99, "Section: Team Atlas Procurement Policy — v3.3 > Hard rules\n\n"+re.sub(r'\s+',' ',sec('doc-14-atlas-procurement-policy.md','Hard rules (any violation = REJECTED)'))[:1200]),
 ("doc-01-nimbus-cloud.md", 0.99, "Section: Nimbus Cloud — Always Free Compute Tier > Signup and verification\n\n"+re.sub(r'\s+',' ',sec('doc-01-nimbus-cloud.md','Signup and verification'))),
 ("doc-01-nimbus-cloud.md", 0.98, "Section: Nimbus Cloud — Always Free Compute Tier > Free tier specifications\n\n"+re.sub(r'\s+',' ',sec('doc-01-nimbus-cloud.md','Free tier specifications (as published 2026-11-20)'))),
 ("doc-01-nimbus-cloud.md", 0.95, "Section: Nimbus Cloud — Always Free Compute Tier > Limits and billing\n\n"+re.sub(r'\s+',' ',sec('doc-01-nimbus-cloud.md','Limits and billing'))),
 ("doc-13-changelog-2026-12.md", 0.93, "Section: Vendor Changelog — December 2026 > 2026-12-10 — Nimbus Cloud (doc-01)\n\n"+re.sub(r'\s+',' ',sec('doc-13-changelog-2026-12.md','2026-12-10 — Nimbus Cloud (doc-01)'))),
]
cblock="\n\n".join(f"[{i+1}] doc={d} | relevance={s:.3f}\n{txt}" for i,(d,s,txt) in enumerate(chunks))
scout={"task_id":"T01","service":"Nimbus Cloud","verdict":"APPROVED","blockers":[],"facts":{"arm_vcpu":2,"ram_gb":4,"block_storage_gb":100,"egress_tb":10,"singapore_region":True},"citations":["doc-01-nimbus-cloud.md"],"rationale":"draft"}
memb=f"[M1] score=0.72 id=mem-scout\n[TOKENLEDGER][T01][SCOUT] ScoutAgent draft: "+json.dumps(scout)
user=prompts.meko_verifier(t, memb, cblock)
msgs=[{"role":"system","content":prompts.VERIFIER_SYS},{"role":"user","content":user}]
print("prompt chars", len(user)+len(prompts.VERIFIER_SYS))
for pk, model, mt in [("inferway","qwen/qwen4-35b-a3b-uncensored",1400), ("sybil","deepseek-ai/DeepSeek-V4.1-Flash-1214",1400)]:
    ok, missing=R.configured(pk)
    if not ok: print(pk,"missing",missing); continue
    t0=time.time()
    try:
        res=R.call_provider(pk, model, msgs, mt, 0.0, 150.0)
        dt=time.time()-t0
        u=res.get("usage") or {}
        parsed=llm.extract_json(res["text"])
        print(f"== {pk} {dt:.1f}s text_len={len(res['text'])} parsed={parsed is not None} usage={json.dumps(u)[:200]}")
        print("   reasoning:", (res.get('reasoning') or '')[:150].replace('\n',' '))
        print("   text head:", res['text'][:260].replace('\n',' '))
        if parsed: print("   PARSED verdict/blockers/corr:", parsed.get('verdict'), parsed.get('blockers'), str(parsed.get('corrections'))[:200])
    except Exception as e:
        print("==",pk,"ERR",str(e)[:200])
    time.sleep(2)
