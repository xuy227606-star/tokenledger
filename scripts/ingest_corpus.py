#!/usr/bin/env python3
"""Upload the TokenLedger corpus to the Meko datapack knowledge base.

Usage:
  python3 scripts/ingest_corpus.py --group core
  python3 scripts/ingest_corpus.py --group pack2
  python3 scripts/ingest_corpus.py --group pack3

Manifest (results/kb_manifest.json) records each filename, sha256, key and indexing state so
re-runs are idempotent and every uploaded doc is auditable.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from agentlib.meko_client import MekoMCP  # noqa: E402
from agentlib.meko_kb import get_indexer_conversation, upload_group  # noqa: E402

GROUPS = {
    "core": sorted((ROOT / "corpus").glob("doc-*.md")),
    "pack2": sorted((ROOT / "corpus" / "scale_packs" / "pack2").glob("*.md")),
    "pack3": sorted((ROOT / "corpus" / "scale_packs" / "pack3").glob("*.md")),
}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--group", choices=list(GROUPS), required=True)
    args = ap.parse_args()
    paths = GROUPS[args.group]
    m = MekoMCP()
    m.initialize()
    state_path = ROOT / "results" / "meko_state.json"
    conv = get_indexer_conversation(m, state_path)
    manifest_path = ROOT / "results" / "kb_manifest.json"
    manifest = upload_group(m, conv, paths, manifest_path)
    sel = [e for e in manifest if e["filename"] in {p.name for p in paths}]
    done = sum(1 for e in sel if e.get("state") == "completed")
    print(json.dumps({"group": args.group, "docs": len(paths), "completed": done,
                      "states": {e["filename"]: e.get("state") for e in sel}}, ensure_ascii=False, indent=1))
    return 0 if done == len(paths) else 1


if __name__ == "__main__":
    sys.exit(main())
