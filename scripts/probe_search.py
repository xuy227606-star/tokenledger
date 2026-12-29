import json, sys, os
sys.path.insert(0, ".")
from agentlib.meko_client import MekoMCP
DP="8d0890af-b5c2-4fde-939e-8502f475dd1b"
m=MekoMCP(); m.initialize()
tasks=json.load(open("tasks/tasks.json"))["tasks"]
t=tasks[0]
r=m.call_tool("conversation_create", {"agent_id":"tokenledger:probe","datapack_id":DP,"title":"probe search T01"})
conv=r["payload"]["id"]
res=m.call_tool("context_search", {"query": t["question"], "conversation_id": conv, "agent_id":"tokenledger:probe", "datapack_id":DP, "limit":6})
p=res["payload"]
print("TOP KEYS:", list(p.keys()))
print(json.dumps({k:v for k,v in p.items() if k not in ("conversations","memories","knowledge_base","results","kb","memory","buckets")}, ensure_ascii=False)[:1500])
for k,v in p.items():
    if isinstance(v, list):
        print("\nBUCKET", k, "len", len(v))
        for i,item in enumerate(v[:8]):
            if isinstance(item, dict):
                print(" ", i, {kk:(str(vv)[:160] if kk in ("text","content","chunk","snippet") else vv) for kk,vv in item.items() if kk not in ("embedding",)})
    elif isinstance(v, dict):
        print("\nBUCKET dict", k, list(v.keys()))
        for kk,vv in v.items():
            if isinstance(vv, list):
                print("  sub-list", kk, len(vv))
                for i,item in enumerate(vv[:8]):
                    if isinstance(item, dict):
                        print("   ", i, {a:(str(b)[:140] if a in ("text","content","chunk","snippet") else b) for a,b in item.items() if a not in ("embedding",)})
