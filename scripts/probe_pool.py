import json, sys
sys.path.insert(0,".")
from agentlib.meko_client import MekoMCP
from agentlib import corpus
DP="8d0890af-b5c2-4fde-939e-8502f475dd1b"
m=MekoMCP(); m.initialize()
t=json.load(open("tasks/tasks.json"))["tasks"][0]
r=m.call_tool("conversation_create", {"agent_id":"tokenledger:probe","datapack_id":DP,"title":"probe pool"})
conv=r["payload"]["id"]
def show(label, query, limit=10):
    res=m.call_tool("context_search", {"query": query, "conversation_id": conv, "agent_id":"tokenledger:probe", "datapack_id":DP, "limit": limit})
    p=res["payload"]; kb=(p.get("results") or {}).get("knowledge_base") or []
    kb=sorted(kb, key=lambda c: c.get("rerank_score") or 0, reverse=True)
    print(f"\n===== {label}: query={query[:100]!r} returned={len(kb)} mq={p.get('match_quality')}")
    for i,c in enumerate(kb):
        txt=c.get("chunk_text","")
        doc=corpus.resolve_chunk_doc(txt, c.get("document_id",""))
        sec=txt.split("\n")[0][:80]
        print(f"{i:2d} {c.get('rerank_score'):.3f} {c.get('match_type'):8s} {doc:34s} {sec}")
show("T01 question", t["question"])
show("Policy+changelog only", "Team Atlas Procurement Policy v3.3 hard rules P1-P7 blocker codes and December 2026 changelog updates for free tier quotas retention")
show("Nimbus signup", "Nimbus Cloud signup verification credit card requirement SMS KYC free tier region availability commercial use hard cap")
m.call_tool("conversation_delete", {"conversation_id":conv,"agent_id":"tokenledger:probe","datapack_id":DP})
