"""Knowledge-base ingestion helpers for Meko (presigned S3 POST upload flow)."""
from __future__ import annotations

import base64
import hashlib
import json
import mimetypes
import os
import re
import time
import urllib.request
import uuid
from pathlib import Path

from .meko_client import MekoMCP, MekoError

DATAPACK_ID = os.environ.get("MEKO_DATAPACK_ID", "8d0890af-b5c2-4fde-939e-8502f475dd1b")
INDEXER_AGENT = "tokenledger:indexer"


def get_indexer_conversation(m: MekoMCP, state_path: Path) -> str:
    state = {}
    if state_path.exists():
        state = json.loads(state_path.read_text())
    conv = state.get("indexer_conversation_id")
    if conv:
        return conv
    r = m.call_tool("conversation_create", {
        "agent_id": INDEXER_AGENT, "datapack_id": DATAPACK_ID,
        "title": "TokenLedger corpus ingestion (KB upload log)",
        "metadata": json.dumps({"purpose": "tokenledger-kb-ingest"}),
    })
    conv = r["payload"].get("id") or r["payload"].get("conversation_id")
    if not conv:
        raise MekoError(f"conversation_create failed: {r['payload']}")
    state["indexer_conversation_id"] = conv
    state_path.write_text(json.dumps(state, indent=2))
    return conv


def _multipart(fields: dict[str, str], filename: str, data: bytes) -> tuple[bytes, str]:
    boundary = "----TokenLedgerBoundary" + uuid.uuid4().hex
    lines: list[bytes] = []
    for k, v in fields.items():
        lines.append(f"--{boundary}\r\n".encode())
        lines.append(f'Content-Disposition: form-data; name="{k}"\r\n\r\n'.encode())
        lines.append(str(v).encode("utf-8"))
        lines.append(b"\r\n")
    ctype = mimetypes.guess_type(filename)[0] or "application/octet-stream"
    lines.append(f"--{boundary}\r\n".encode())
    lines.append(f'Content-Disposition: form-data; name="file"; filename="{filename}"\r\n'.encode())
    lines.append(f"Content-Type: {ctype}\r\n\r\n".encode())
    lines.append(data)
    lines.append(b"\r\n")
    lines.append(f"--{boundary}--\r\n".encode())
    return b"".join(lines), f"multipart/form-data; boundary={boundary}"


def upload_document(m: MekoMCP, conv: str, path: Path) -> dict:
    """Call knowledgebase_upload_document, S3 POST the bytes, return upload metadata."""
    data = path.read_bytes()
    sha = hashlib.sha256(data).hexdigest()
    head = base64.b64encode(data[:3072]).decode()
    res = m.call_tool("knowledgebase_upload_document", {
        "filename": path.name, "size": len(data), "content_hash": sha,
        "conversation_id": conv, "content_head_base64": head,
        "datapack_id": DATAPACK_ID, "agent_id": INDEXER_AGENT,
    })
    payload = res["payload"] or {}
    if res.get("is_error") or "error" in payload:
        raise MekoError(f"upload_document error for {path.name}: {payload}")
    key = payload.get("key")
    if payload.get("already_uploaded"):
        return {"filename": path.name, "key": key, "already_uploaded": True, "sha256": sha, "size": len(data)}
    url = payload.get("url")
    fields = payload.get("fields") or {}
    body, ctype = _multipart(fields, path.name, data)
    req = urllib.request.Request(url, data=body, method="POST",
                                 headers={"Content-Type": ctype, "Content-Length": str(len(body))})
    with urllib.request.urlopen(req, timeout=120) as resp:
        status = resp.status
        if status not in (200, 201, 204):
            raise MekoError(f"S3 upload failed HTTP {status} for {path.name}")
    return {"filename": path.name, "key": key, "already_uploaded": False, "sha256": sha, "size": len(data), "s3_status": status}


TERMINAL_OK = {"completed", "complete", "ready", "indexed", "success"}
TERMINAL_BAD = {"failed", "error", "rejected"}


def document_status(m: MekoMCP, conv: str, key: str) -> dict:
    res = m.call_tool("knowledgebase_document_status", {
        "document_key": key, "conversation_id": conv, "datapack_id": DATAPACK_ID, "agent_id": INDEXER_AGENT,
    })
    return res["payload"] or {}


def wait_for_documents(m: MekoMCP, conv: str, keys: list[str], timeout_s: float = 180.0) -> dict[str, dict]:
    """Poll statuses until all keys reach a terminal state or timeout."""
    t0 = time.time()
    out: dict[str, dict] = {}
    pending = list(keys)
    while pending and time.time() - t0 < timeout_s:
        still = []
        for k in pending:
            st = document_status(m, conv, k)
            state = str(st.get("state") or st.get("status") or "").lower()
            out[k] = st
            if any(s in state for s in TERMINAL_OK) or any(s in state for s in TERMINAL_BAD):
                continue
            still.append(k)
        pending = still
        if pending:
            time.sleep(4)
    for k in pending:
        out.setdefault(k, {"state": "timeout"})
    return out


def upload_group(m: MekoMCP, conv: str, paths: list[Path], manifest_path: Path) -> list[dict]:
    manifest = json.loads(manifest_path.read_text()) if manifest_path.exists() else []
    done = {e["filename"]: e for e in manifest if e.get("state") == "completed"}
    todo = [p for p in paths if p.name not in done]
    for p in todo:
        meta = upload_document(m, conv, p)
        meta["state"] = "uploaded"
        manifest = [e for e in manifest if e["filename"] != p.name] + [meta]
        manifest_path.write_text(json.dumps(manifest, indent=2))
    # poll all not-yet-completed
    to_poll = [e["key"] for e in manifest if e["filename"] in {p.name for p in paths} and e.get("state") != "completed" and e.get("key")]
    key_to_name = {e["key"]: e["filename"] for e in manifest if e.get("key")}
    if to_poll:
        statuses = wait_for_documents(m, conv, to_poll, timeout_s=180)
        for e in manifest:
            k = e.get("key")
            if k in statuses:
                st = statuses[k]
                state = str(st.get("state") or st.get("status") or "").lower()
                e["state"] = "completed" if any(s in state for s in TERMINAL_OK) else (state or "unknown")
                e["status_payload"] = {kk: vv for kk, vv in st.items() if kk in ("state", "status", "chunk_count", "num_chunks", "error", "message")}
        manifest_path.write_text(json.dumps(manifest, indent=2))
    return manifest
