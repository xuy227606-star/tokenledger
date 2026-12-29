import json, sys
sys.path.insert(0,".")
from agentlib.meko_client import MekoMCP
from agentlib import corpus
DP="8d0890af-b5c2-4fde-939e-8502f475dd1b"
m=MekoMCP(); m.initialize()
r=m.call_tool("conversation_create", {"agent_id":"tokenledger:probe","datapack_id":DP,"title":"probe rich queries"})
conv=r["payload"]["id"]
tasks={t["id"]:t for t in json.load(open("tasks/tasks.json"))["tasks"]}
def show(label, query):
    res=m.call_tool("context_search", {"query": query, "conversation_id": conv, "agent_id":"tokenledger:probe", "datapack_id":DP, "limit": 10})
    p=res["payload"]; kb=(p.get("results") or {}).get("knowledge_base") or []
    kb=sorted(kb, key=lambda c: c.get("rerank_score") or 0, reverse=True)
    print(f"\n===== {label} returned={len(kb)} mq={p.get('match_quality')} query_len={len(query)}")
    for i,c in enumerate(kb):
        txt=c.get("chunk_text","")
        doc=corpus.resolve_chunk_doc(txt, c.get("document_id",""))
        print(f"{i:2d} {c.get('rerank_score'):.3f} {c.get('match_type'):8s} {doc:34s} {txt.split(chr(10))[0][:85]}")
q1 = tasks["T01"]["question"] + " Focus on: signup verification requirements (credit card, SMS, KYC), region availability in Singapore, commercial use, free-tier quota limits, and December 2026 changelog updates."
show("T01 rich", q1)
q5 = tasks["T05"]["question"] + " Focus on: signup verification requirements (credit card, SMS, KYC), region availability in Singapore, commercial use, free-tier credit limits, auto-recharge and hard caps, and December 2026 changelog updates."
show("T05 rich", q5)
m.call_tool("conversation_delete", {"conversation_id":conv,"agent_id":"tokenledger:probe","datapack_id":DP})
