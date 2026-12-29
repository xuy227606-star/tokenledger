import base64, hashlib, json, os, sys, urllib.request, time
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from agentlib.meko_client import MekoMCP

DP = "8d0890af-b5c2-4fde-939e-8502f475dd1b"
m = MekoMCP()
m.initialize()
r = m.call_tool("conversation_create", {"agent_id": "tokenledger:indexer", "datapack_id": DP, "title": "tokenledger-ingest-probe"})
print("conv_create:", json.dumps(r["payload"], ensure_ascii=False)[:400])
conv = r["payload"].get("id") or r["payload"].get("conversation_id")
print("conv id:", conv)
d = m.call_tool("datapack_describe", {"datapack_id": DP, "include_status": True, "conversation_id": conv})
print("describe:", json.dumps(d["payload"], ensure_ascii=False)[:1200])

path = "corpus/doc-01-nimbus-cloud.md"
data = open(path, "rb").read()
args = {"filename": os.path.basename(path), "size": len(data), "content_hash": hashlib.sha256(data).hexdigest(),
        "conversation_id": conv, "content_head_base64": base64.b64encode(data[:3072]).decode(),
        "datapack_id": DP, "agent_id": "tokenledger:indexer"}
up = m.call_tool("knowledgebase_upload_document", args)
p = up["payload"]
print("upload keys:", list(p.keys()) if isinstance(p, dict) else type(p))
safe = {k: (v if k not in ("upload_url","url","presigned_url") else str(v)[:80]+"...") for k,v in (p.items() if isinstance(p,dict) else [])}
print("upload payload(safe):", json.dumps(safe, ensure_ascii=False)[:800])
open("results/.probe_conv.txt","w").write(conv or "")
