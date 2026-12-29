"""Minimal stdlib MCP (Streamable HTTP) client for Meko Cloud.

Auth: reads MEKO_API_KEY from the process environment (injected by the vault;
never written to disk). Endpoint: https://mcp.mekodata.ai/mcp
"""
from __future__ import annotations

import json
import os
import time
import urllib.error
import urllib.request
from typing import Any

DEFAULT_URL = "https://mcp.mekodata.ai/mcp"
UA = "meko-mcp-installer/1.0"


class MekoError(RuntimeError):
    pass


class MekoMCP:
    def __init__(self, url: str = DEFAULT_URL, api_key: str | None = None,
                 timeout: float = 90.0):
        self.url = url
        self.api_key = api_key or os.environ.get("MEKO_API_KEY", "")
        if not self.api_key:
            raise MekoError("MEKO_API_KEY is not set in this process environment")
        self.timeout = timeout
        self.session_id: str | None = None
        self._id = 0

    # ---- low level -------------------------------------------------------
    def _headers(self) -> dict[str, str]:
        h = {
            "Content-Type": "application/json",
            "Accept": "application/json, text/event-stream",
            "User-Agent": UA,
            "Authorization": f"Bearer {self.api_key}",
        }
        if self.session_id:
            h["Mcp-Session-Id"] = self.session_id
        return h

    def _parse_body(self, raw: bytes, content_type: str) -> Any:
        text = raw.decode("utf-8", "replace").strip()
        if not text:
            return None
        if "text/event-stream" in content_type or text.startswith("data:") or "\ndata:" in text:
            out = None
            for line in text.splitlines():
                line = line.strip()
                if line.startswith("data:"):
                    payload = line[5:].strip()
                    if not payload or payload == "[DONE]":
                        continue
                    try:
                        out = json.loads(payload)
                    except json.JSONDecodeError:
                        continue
            return out
        try:
            return json.loads(text)
        except json.JSONDecodeError:
            return {"raw": text}

    def _post(self, payload: dict, expect_response: bool = True) -> Any:
        data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        req = urllib.request.Request(self.url, data=data, headers=self._headers(), method="POST")
        try:
            with urllib.request.urlopen(req, timeout=self.timeout) as resp:
                ctype = resp.headers.get("Content-Type", "")
                sid = resp.headers.get("Mcp-Session-Id")
                if sid:
                    self.session_id = sid
                raw = resp.read()
                if resp.status == 202 and not expect_response:
                    return None
                return self._parse_body(raw, ctype)
        except urllib.error.HTTPError as exc:
            body = exc.read().decode("utf-8", "replace")[:500]
            raise MekoError(f"HTTP {exc.code}: {body}") from exc
        except urllib.error.URLError as exc:
            raise MekoError(f"network error: {exc.reason}") from exc

    # ---- protocol --------------------------------------------------------
    def initialize(self) -> dict:
        self._id += 1
        body = {
            "jsonrpc": "2.0", "id": self._id, "method": "initialize",
            "params": {
                "protocolVersion": "2025-03-26",
                "capabilities": {},
                "clientInfo": {"name": "tokenledger-benchmark", "version": "1.0"},
            },
        }
        res = self._post(body)
        if isinstance(res, dict) and "error" in res:
            raise MekoError(f"initialize error: {res['error']}")
        # notifications/initialized (no response expected)
        try:
            self._post({"jsonrpc": "2.0", "method": "notifications/initialized"}, expect_response=False)
        except MekoError:
            pass
        return res.get("result", res) if isinstance(res, dict) else res

    def list_tools(self) -> list[dict]:
        self._id += 1
        res = self._post({"jsonrpc": "2.0", "id": self._id, "method": "tools/list", "params": {}})
        if "error" in res:
            raise MekoError(f"tools/list error: {res['error']}")
        return res["result"].get("tools", [])

    def call_tool(self, name: str, arguments: dict | None = None, retries: int = 2) -> dict:
        """Call a Meko tool and return parsed JSON payload (dict) + raw envelope."""
        last_err: Exception | None = None
        for attempt in range(retries + 1):
            try:
                self._id += 1
                body = {
                    "jsonrpc": "2.0", "id": self._id, "method": "tools/call",
                    "params": {"name": name, "arguments": arguments or {}},
                }
                res = self._post(body)
                if isinstance(res, dict) and "error" in res:
                    raise MekoError(f"tools/call {name}: {res['error']}")
                result = res.get("result", {}) if isinstance(res, dict) else {}
                texts = []
                for c in result.get("content", []) or []:
                    if isinstance(c, dict) and c.get("type") == "text":
                        texts.append(c.get("text", ""))
                payload: Any = None
                joined = "\n".join(texts).strip()
                if joined:
                    try:
                        payload = json.loads(joined)
                    except json.JSONDecodeError:
                        payload = {"text": joined}
                if payload is None and "structuredContent" in result:
                    payload = result["structuredContent"]
                return {"payload": payload, "is_error": bool(result.get("isError")), "raw": result}
            except MekoError as exc:
                last_err = exc
                if "HTTP 4" in str(exc) and "429" not in str(exc):
                    break
                time.sleep(1.5 * (attempt + 1))
        raise last_err  # type: ignore[misc]
