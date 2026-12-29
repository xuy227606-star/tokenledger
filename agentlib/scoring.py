"""Deterministic scoring of structured answers against tasks.json ground truth.

Rubric component types:
  exact           exact match after normalization (string casefold / bool / number)
  numeric         numeric match within absolute tolerance
  exact_contains  candidate string contains expected string (case-insensitive)
  set_f1          F1 between candidate list and expected list (blocker codes, service sets)
  set_f1_multi    several set_f1 paths, weight split evenly
  exact_all       several exact paths, weight split evenly
  facts           several typed fields, weight split evenly
  citations       recall of required docs in the candidate's citations list

Scores are out of 100 per task.
"""
from __future__ import annotations

import json
import re
from typing import Any

ROOT_DOC_ALIASES = re.compile(r"doc-\d\d(?:-[a-z0-9]+)*")


def _norm_str(s: Any) -> str:
    s = str(s).strip()
    s = re.sub(r"\s+", " ", s)
    return s.strip(" .`\"'").casefold()


def _to_number(v: Any) -> float | None:
    if isinstance(v, bool):
        return None
    if isinstance(v, (int, float)):
        return float(v)
    if isinstance(v, str):
        m = re.search(r"-?[\d,]*\.?\d+", v.replace("$", ""))
        if m:
            try:
                return float(m.group(0).replace(",", ""))
            except ValueError:
                return None
    return None


def _to_bool(v: Any) -> bool | None:
    if isinstance(v, bool):
        return v
    if isinstance(v, str):
        s = v.strip().casefold()
        if s in ("true", "yes", "1"):
            return True
        if s in ("false", "no", "0"):
            return False
    if isinstance(v, (int, float)) and v in (0, 1):
        return bool(v)
    return None


def _get_path(obj: Any, path: str) -> Any:
    cur = obj
    for part in path.split("."):
        if isinstance(cur, dict):
            if part in cur:
                cur = cur[part]
                continue
            # case-insensitive key lookup
            found = False
            for k in cur:
                if str(k).casefold() == part.casefold():
                    cur = cur[k]
                    found = True
                    break
            if found:
                continue
            return None
        return None
    return cur


def _norm_doc_id(v: Any) -> str | None:
    s = str(v).strip().lower()
    s = s.split("/")[-1]
    m = re.search(r"(doc-\d\d(?:-[a-z0-9-]+)?)", s)
    if m:
        return m.group(1).removesuffix(".md")
    return s or None


def normalize_answer(task_id: str, ans: Any) -> dict:
    """Light structural normalization so slightly different but valid shapes can be scored."""
    if not isinstance(ans, dict):
        return {}
    out = dict(ans)
    # unwrap nested {"answer": {...}} if a model wrapped it
    if len(out) == 1 and isinstance(next(iter(out.values())), dict) and task_id.lower() in str(out.keys()).lower():
        out = next(iter(out.values()))
    if task_id == "T09" and isinstance(out.get("rejected"), list):
        conv = {}
        for item in out["rejected"]:
            if isinstance(item, dict):
                name = item.get("service") or item.get("name")
                if name:
                    conv[name] = item.get("blockers", [])
        out["rejected"] = conv
    return out


def _f1(expected: list, candidate: Any) -> tuple[float, str]:
    exp = {_norm_str(x) for x in expected}
    if not isinstance(candidate, list):
        return (0.0, f"candidate not a list: {type(candidate).__name__}")
    cand = {_norm_str(x) for x in candidate}
    if not exp and not cand:
        return (1.0, "both empty")
    if not exp and cand:
        return (0.0, f"expected empty, got {sorted(cand)}")
    if not cand:
        return (0.0, f"missing {sorted(exp)}")
    inter = exp & cand
    p = len(inter) / len(cand) if cand else 0.0
    r = len(inter) / len(exp) if exp else 0.0
    f1 = 0.0 if (p + r) == 0 else 2 * p * r / (p + r)
    detail = f"hit={sorted(inter)} missing={sorted(exp - cand)} extra={sorted(cand - exp)}"
    return (f1, detail)


def _score_field(field: dict, expected: Any, candidate: Any) -> tuple[float, str]:
    ftype = field["type"]
    if ftype == "exact":
        if isinstance(expected, bool):
            cb = _to_bool(candidate)
            return (1.0 if cb is expected else 0.0, f"expected={expected} got={candidate!r}")
        if isinstance(expected, (int, float)) and not isinstance(expected, bool):
            cn = _to_number(candidate)
            return (1.0 if cn is not None and abs(cn - float(expected)) <= 1e-9 else 0.0,
                    f"expected={expected} got={candidate!r}")
        ok = candidate is not None and _norm_str(candidate) == _norm_str(expected)
        return (1.0 if ok else 0.0, f"expected={expected!r} got={candidate!r}")
    if ftype == "numeric":
        tol = float(field.get("tolerance", 0.01))
        cn = _to_number(candidate)
        ok = cn is not None and abs(cn - float(expected)) <= tol + 1e-9
        return (1.0 if ok else 0.0, f"expected={expected}±{tol} got={candidate!r}")
    if ftype == "exact_contains":
        ok = candidate is not None and _norm_str(expected) in _norm_str(candidate)
        return (1.0 if ok else 0.0, f"expected contains {expected!r} got={candidate!r}")
    raise ValueError(f"unknown field type {ftype}")


def score_answer(task: dict, raw_answer: Any) -> dict:
    tid = task["id"]
    gt = task["ground_truth"]
    ans = normalize_answer(tid, raw_answer)
    breakdown = []
    total = 0.0
    for comp in task["rubric"]:
        w = float(comp["weight"])
        ctype = comp["type"]
        earned = 0.0
        detail = ""
        if ctype == "exact":
            exp = _get_path(gt, comp["path"])
            cand = _get_path(ans, comp["path"])
            frac, detail = _score_field({"type": "exact"}, exp, cand)
            earned = w * frac
        elif ctype == "set_f1":
            exp = _get_path(gt, comp["path"]) or []
            cand = _get_path(ans, comp["path"])
            frac, detail = _f1(exp, cand if isinstance(cand, list) else None)
            earned = w * frac
        elif ctype == "facts":
            fields = comp["fields"]
            per = w / len(fields)
            parts = []
            for f in fields:
                exp = _get_path(gt, f["path"])
                cand = _get_path(ans, f["path"])
                frac, d = _score_field(f, exp, cand)
                earned += per * frac
                parts.append(f"{f['path']}:{frac:.2f} ({d})")
            detail = "; ".join(parts)
        elif ctype == "exact_all":
            fields = comp["fields"]
            per = w / len(fields)
            parts = []
            for f in fields:
                exp = _get_path(gt, f["path"])
                cand = _get_path(ans, f["path"])
                frac, d = _score_field({"type": f.get("type", "exact")}, exp, cand)
                earned += per * frac
                parts.append(f"{f['path']}:{frac:.2f} ({d})")
            detail = "; ".join(parts)
        elif ctype == "set_f1_multi":
            items = comp["items"]
            per = w / len(items)
            parts = []
            for it in items:
                exp = _get_path(gt, it["path"]) or []
                cand = _get_path(ans, it["path"])
                frac, d = _f1(exp, cand if isinstance(cand, list) else None)
                earned += per * frac
                parts.append(f"{it['path']}:{frac:.2f} ({d})")
            detail = "; ".join(parts)
        elif ctype == "citations":
            req = comp["required_docs"]
            cand = ans.get("citations")
            if isinstance(cand, str):
                cand = re.split(r"[,\n;]", cand)
            got = {_norm_doc_id(c) for c in (cand or []) if c}
            got_short = {g.split("-")[1] if g and g.startswith("doc-") and "-" in g else g for g in got if g}
            req_norm = [_norm_doc_id(r) for r in req]
            matched = []
            missing = []
            for r in req_norm:
                short = r.split("-")[1] if r else r
                if r in got or short in got_short:
                    matched.append(r)
                else:
                    missing.append(r)
            frac = len(matched) / len(req_norm)
            earned = w * frac
            detail = f"matched={matched} missing={missing} extra={sorted(got - set(req_norm))}"
        else:
            raise ValueError(f"unknown rubric type {ctype}")
        total += earned
        breakdown.append({"id": comp["id"], "weight": w, "earned": round(earned, 1),
                          "fraction": round(earned / w, 3) if w else 0.0, "detail": detail})
    return {"score": round(total, 1), "breakdown": breakdown, "normalized_answer": ans}
