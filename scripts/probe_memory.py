import json, sys
sys.path.insert(0, ".")
from agentlib.meko_client import MekoMCP
DP="8d0890af-b5c2-4fde-939e-8502f475dd1b"
m=MekoMCP(); m.initialize()
r=m.call_tool("conversation_create", {"agent_id":"tokenledger:probe","datapack_id":DP,"title":"tokenledger-probe-memory"})
conv=r["payload"]["id"]; print("conv", conv)
ma=m.call_tool("memory_add", {"text":"[TOKENLEDGER][PROBE] Probe memory: T99 Nimbus Cloud free tier requires a credit card (probe fact).", "conversation_id":conv, "agent_id":"tokenledger:team", "metadata": json.dumps({"task_id":"T99","role":"probe"}), "datapack_id":DP})
print("memory_add payload:", json.dumps(ma["payload"], ensure_ascii=False)[:500])
ms=m.call_tool("memory_search", {"query":"T99 Nimbus Cloud probe finding", "conversation_id":conv, "agent_id":"tokenledger:team", "limit":3, "datapack_id":DP})
print("memory_search payload keys:", list(ms["payload"].keys()) if isinstance(ms["payload"],dict) else type(ms["payload"]))
print("memory_search sample:", json.dumps(ms["payload"], ensure_ascii=False)[:1200])
cs=m.call_tool("context_search", {"query":"Nimbus Cloud credit card required free tier", "conversation_id":conv, "agent_id":"tokenledger:team", "limit":4, "datapack_id":DP})
p=cs["payload"]
print("context_search memory bucket:", json.dumps(p["results"]["memory"], ensure_ascii=False)[:800])
print("context_search conv bucket len:", len(p["results"]["conversation"]))
am=m.call_tool("conversation_add_message", {"conversation_id":conv, "agent_id":"tokenledger:probe", "input":"probe input: what does Nimbus require?", "output":"probe output: a credit card.", "reasoning":"probe reasoning", "metadata": json.dumps({"probe":True}), "plan":["Ran probe"], "seed":"probe-seed-1", "datapack_id":DP})
print("add_message payload:", json.dumps(am["payload"], ensure_ascii=False)[:500])
mid = am["payload"].get("message_id") or am["payload"].get("id") or am["payload"].get("message",{}).get("id")
tk=m.call_tool("track_token_usage", {"conversation_id":conv, "agent_id":"tokenledger:probe", "name":"LLM Response", "input_tokens":123, "output_tokens":45, "total_tokens":168, "model":"probe-model", "message_id": mid, "datapack_id":DP})
print("track_token_usage payload:", json.dumps(tk["payload"], ensure_ascii=False)[:400])
cg=m.call_tool("conversation_get", {"conversation_id":conv, "agent_id":"tokenledger:probe", "include_messages":True, "datapack_id":DP})
print("conversation_get payload:", json.dumps(cg["payload"], ensure_ascii=False)[:700])
# cleanup probe memory
mid_mem = (ma["payload"] or {}).get("id") or (ma["payload"] or {}).get("memory_id")
print("mem id:", mid_mem)
if mid_mem:
    md=m.call_tool("memory_delete_by_id", {"memory_id": mid_mem, "conversation_id":conv, "datapack_id":DP})
    print("delete:", json.dumps(md["payload"], ensure_ascii=False)[:300])
dd=m.call_tool("conversation_delete", {"conversation_id":conv, "agent_id":"tokenledger:probe", "datapack_id":DP})
print("conv delete:", dd["payload"])
