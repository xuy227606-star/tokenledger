import json, os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from agentlib.meko_client import MekoMCP

m = MekoMCP()
info = m.initialize()
print("INIT:", json.dumps(info, ensure_ascii=False)[:500])
tools = m.list_tools()
print("TOOLS:", len(tools))
wanted = ["conversation_create","conversation_add_message","conversation_get","conversation_delete","context_search",
          "memory_add","memory_search","knowledgebase_upload_document","knowledgebase_document_status",
          "knowledgebase_search","track_token_usage","artifact_put","artifact_get","datapack_describe","datapack_list",
          "memory_get_by_id","memory_update"]
out = {}
for t in tools:
    if t["name"] in wanted:
        out[t["name"]] = {"description": t.get("description","")[:1200], "inputSchema": t.get("inputSchema")}
with open("docs/meko_tools_schema.json","w") as f:
    json.dump(out, f, ensure_ascii=False, indent=2)
print("saved", len(out))
for t in tools:
    print("-", t["name"])
