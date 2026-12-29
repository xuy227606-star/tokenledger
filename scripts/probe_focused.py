import json, sys
sys.path.insert(0,".")
from agentlib.meko_client import MekoMCP
from agentlib import corpus
DP="8d0890af-b5c2-4fde-939e-8502f475dd1b"
m=MekoMCP(); m.initialize()
r=m.call_tool("conversation_create", {"agent_id":"tokenledger:probe","datapack_id":DP,"title":"probe focused queries"})
conv=r["payload"]["id"]
def show(label, query):
    res=m.call_tool("context_search", {"query": query, "conversation_id": conv, "agent_id":"tokenledger:probe", "datapack_id":DP, "limit": 10})
    p=res["payload"]; kb=(p.get("results") or {}).get("knowledge_base") or []
    kb=sorted(kb, key=lambda c: c.get("rerank_score") or 0, reverse=True)
    print(f"\n===== {label} returned={len(kb)} mq={p.get('match_quality')} qlen={len(query)}")
    for i,c in enumerate(kb):
        txt=c.get("chunk_text","")
        doc=corpus.resolve_chunk_doc(txt, c.get("document_id",""))
        print(f"{i:2d} {c.get('rerank_score'):.3f} {c.get('match_type'):8s} {doc:34s} {txt.split(chr(10))[0][:85]}")
show("T01 focused", "Nimbus Cloud free tier signup verification credit card SMS KYC region Singapore commercial use limits hard cap changelog")
show("T05 focused", "Orbital GPU free credit signup verification credit card SMS KYC region commercial use auto-recharge hard cap")
m.call_tool("conversation_delete", {"conversation_id":conv,"agent_id":"tokenledger:probe","datapack_id":DP})
