"""Corpus loading, scale selection, and Meko chunk → document filename resolution."""
from __future__ import annotations

import re
from functools import lru_cache
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CORPUS = ROOT / "corpus"
PACK2 = CORPUS / "scale_packs" / "pack2"
PACK3 = CORPUS / "scale_packs" / "pack3"

SCALES = {"1x": [], "2x": ["pack2"], "3x": ["pack2", "pack3"]}

# Global (non-vendor) documents that apply to every task: the policy and the changelog.
POLICY_DOC = "doc-14-atlas-procurement-policy.md"
CHANGELOG_DOC = "doc-13-changelog-2026-12.md"
GLOBAL_DOCS = [CHANGELOG_DOC, POLICY_DOC]


@lru_cache(maxsize=1)
def all_doc_index() -> dict:
    """index: filename -> {"text":..., "title":...} for all 42 docs + blob sha256 per scale."""
    idx = {}
    for d in [CORPUS, PACK2, PACK3]:
        for p in sorted(d.glob("*.md")):
            text = p.read_text()
            title = ""
            for line in text.splitlines():
                if line.startswith("# "):
                    title = line[2:].strip()
                    break
            idx[p.name] = {"text": text, "title": title}
    return idx


def docs_for_scale(scale: str) -> list[tuple[str, str]]:
    """Return [(filename, text)] for a scale label: 1x=14, 2x=28, 3x=42 docs."""
    if scale not in SCALES:
        raise ValueError(f"unknown scale {scale}")
    files: list[Path] = sorted(CORPUS.glob("doc-*.md"))
    for pack in SCALES[scale]:
        files += sorted((CORPUS / "scale_packs" / pack).glob("*.md"))
    out = []
    idx = all_doc_index()
    for p in files:
        out.append((p.name, idx[p.name]["text"]))
    return out


def corpus_block(docs: list[tuple[str, str]]) -> str:
    parts = []
    for name, text in docs:
        parts.append(f"--- DOC: {name} ---\n{text.strip()}")
    return "\n\n".join(parts)


def vendor_entities() -> list[dict]:
    """Rule-based entity vocabulary from the knowledge-base document titles.

    Returns [{"name": ..., "doc": ...}] for the core vendor documents (everything in the 1x
    corpus except the global policy and changelog docs). The entity name is the part of the H1
    title before the em-dash separator (e.g. "Vanta Compute — Trial Offer" -> "Vanta Compute").
    No task answers or task IDs are involved.
    """
    out = []
    for p in sorted(CORPUS.glob("doc-*.md")):
        if p.name in GLOBAL_DOCS:
            continue
        first = p.read_text().splitlines()[0].strip() if p.read_text().strip() else ""
        title = first.lstrip("#").strip()
        name = title.split(" — ")[0].strip()
        if name:
            out.append({"name": name, "doc": p.name})
    return out


def entities_in_text(text: str) -> list[dict]:
    """Find vendor entities from the KB title vocabulary mentioned in `text`.

    Longest names are matched first so a shorter name cannot steal part of a longer one; the
    result is ordered by first occurrence in the text (the order the user names the services).
    """
    if not text:
        return []
    low = text.lower()
    taken: list[tuple[int, int]] = []
    found: list[dict] = []
    for ent in sorted(vendor_entities(), key=lambda e: -len(e["name"])):
        needle = ent["name"].lower()
        start = low.find(needle)
        if start == -1:
            continue
        end = start + len(needle)
        if any(not (end <= a or start >= b) for a, b in taken):
            continue
        taken.append((start, end))
        found.append({**ent, "pos": start})
    found.sort(key=lambda e: e["pos"])
    return [{"name": e["name"], "doc": e["doc"]} for e in found]


def resolve_chunk_doc(chunk_text: str, document_id: str = "") -> str:
    """Map a Meko KB chunk back to its corpus filename.

    Order matters: the 'Section: <H1 title> > <heading>' prefix is the authoritative document title,
    because a policy chunk may *mention* a changelog filename (e.g. doc-13-changelog-2026-12.md)
    in its body text. So check the section title first, then the Doc ID line, then any title.
    """
    if chunk_text.startswith("Section: "):
        head = chunk_text[len("Section: "):].split(" > ")[0].split("\n")[0].strip()
        for fn, meta in all_doc_index().items():
            if meta["title"] and (head == meta["title"] or head.startswith(meta["title"]) or meta["title"].startswith(head)):
                return fn
    m = re.search(r"doc-\d\d(?:-[a-z0-9]+)+", chunk_text)
    if m:
        cand = m.group(0) + ".md"
        if cand in all_doc_index():
            return cand
    for fn, meta in all_doc_index().items():
        if meta["title"] and meta["title"] in chunk_text:
            return fn
    return f"unknown-{document_id[:8]}" if document_id else "unknown"
