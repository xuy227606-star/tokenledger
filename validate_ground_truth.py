#!/usr/bin/env python3
"""Validate tasks/tasks.json ground truth against the corpus documents.

This is intentionally an *independent* derivation path from the hand-written tasks.json:

  1. Every evidence quote in tasks.json must exist verbatim (whitespace-normalized) in the cited doc.
  2. Structured facts are re-parsed from the markdown docs with regexes (tables, rule lines).
  3. Changelog overrides (doc-13) are applied to the "as published" values (doc-01/02/06/12).
  4. The procurement policy rules (doc-14) are evaluated mechanically from the parsed facts to
     re-derive every verdict and blocker-code set.
  5. Arithmetic answers (T05 GPU-hours, T07 rejected events, T08 payout math) are recomputed.
  6. The re-derived answers are compared field-by-field with tasks.json ground_truth.

Exit code 0 = all cross-checks pass. Writes results/ground_truth_validation.json.
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
CORPUS = ROOT / "corpus"
TASKS = json.loads((ROOT / "tasks" / "tasks.json").read_text())
RESULTS = ROOT / "results"

DOCS = {p.name: p.read_text() for p in sorted(CORPUS.glob("doc-*.md"))}
NORM = {k: re.sub(r"\s+", " ", v).strip() for k, v in DOCS.items()}


def norm(s: str) -> str:
    return re.sub(r"\s+", " ", s).strip()


def section(doc: str, heading: str) -> str:
    text = DOCS[doc]
    m = re.search(r"^##\s+" + re.escape(heading) + r"\s*$", text, re.M)
    if not m:
        return ""
    start = m.end()
    nxt = re.search(r"^##\s+", text[start:], re.M)
    end = start + (nxt.start() if nxt else len(text) - start)
    return text[start:end]


def num(s: str) -> float:
    return float(s.replace(",", ""))


errors: list[str] = []
checks: list[dict] = []


def check(name: str, ok: bool, detail: str = "") -> None:
    checks.append({"check": name, "ok": bool(ok), "detail": detail})
    if not ok:
        errors.append(f"{name}: {detail}")


# ---------------------------------------------------------------------------
# 0. Policy doc ↔ tasks.json blocker codes
# ---------------------------------------------------------------------------
policy_doc = TASKS["policy_doc"]
policy_text = DOCS[policy_doc]
policy_codes = set(re.findall(r"Blocker code:\s*`([a-z_]+)`", policy_text))
check("policy_blocker_codes_match", policy_codes == set(TASKS["blocker_codes"].keys()),
      f"policy={sorted(policy_codes)} vs tasks={sorted(TASKS['blocker_codes'])}")
for code, desc in TASKS["blocker_codes"].items():
    check(f"policy_code_has_rule[{code}]", f"`{code}`" in policy_text, desc)

# ---------------------------------------------------------------------------
# 1. Evidence quotes
# ---------------------------------------------------------------------------
n_quotes = 0
for t in TASKS["tasks"]:
    for ev in t["evidence"]:
        n_quotes += 1
        doc = ev["doc"]
        q = norm(ev["quote"])
        ok = doc in NORM and q in NORM[doc]
        check(f"evidence[{t['id']}][{doc}][{q[:44]}...]", ok, q)
    check(f"evidence_count[{t['id']}]", len(t["evidence"]) >= 4, str(len(t["evidence"])))

# ---------------------------------------------------------------------------
# 2. Structured parsing of vendor docs
# ---------------------------------------------------------------------------
VENDORS = {
    "nimbus": "doc-01-nimbus-cloud.md",
    "aether": "doc-02-aether-llm.md",
    "cloudsprint": "doc-03-cloudsprint-sandboxes.md",
    "bountyboard": "doc-04-bountyboard.md",
    "orbital": "doc-05-orbital-gpu.md",
    "prisa": "doc-06-prisa-analytics.md",
    "vanta": "doc-07-vanta-compute.md",
    "kite": "doc-08-kite-messaging.md",
    "honeydew": "doc-09-honeydew-data.md",
    "northstar": "doc-10-northstar-sandbox.md",
    "quartz": "doc-11-quartz-vector.md",
    "fathom": "doc-12-fathom-audio.md",
}


def parse_card(text: str) -> bool:
    t = norm(text).lower()
    if "no credit card" in t:
        return False
    if re.search(r"credit card[^.]*?:\s*yes", t):
        return True
    if re.search(r"credit card(?: required)?:\s*(no|not required)", t):
        return False
    raise ValueError("could not parse card requirement")


def parse_sms(text: str) -> bool:
    t = norm(text).lower()
    if re.search(r"phone number \(sms\) verification required at signup:\s*yes", t):
        return True
    if re.search(r"sms verification:\s*required", t):
        return True
    if re.search(r"sms(?: verification)?:\s*(not required|no|required: no)", t):
        return False
    if "no sms" in t:
        return False
    raise ValueError("could not parse sms requirement")


def parse_kyc(text: str) -> str:
    t = norm(text).lower()
    if re.search(r"kyc:\s*required at signup", t):
        return "signup"
    if "kyc: required only when" in t and "withdrawal" in t:
        return "withdrawal_only"
    if re.search(r"kyc:\s*not required", t) or "no kyc" in t:
        return "none"
    raise ValueError("could not parse kyc requirement")


def parse_singapore(text: str) -> bool:
    sec = norm(section(text and "" or "", "")) if False else None
    # Caller passes the region section text
    t = norm(text).lower()
    neg = ["no apac or singapore", "does not operate an apac or singapore", "there is no apac",
           "no singapore or apac", "gets no endpoint and is not supported",
           "free trial can only send to us test numbers"]
    if any(n in t for n in neg):
        return False
    return "singapore" in t or "worldwide" in t or "global" in t


def parse_commercial(text: str) -> bool:
    t = norm(text).lower()
    if "not allowed on the free tier" in t:
        return False
    if "non-commercial use only" in t:
        return False
    if "evaluation only; commercial use requires the paid plan" in t:
        return False
    if "commercial use is now permitted on the free tier" in t:
        return True
    if re.search(r"(allowed|permitted)", t):
        return True
    raise ValueError("could not parse commercial use")


def parse_p6(text: str) -> bool:
    """Return True when the doc states an auto-conversion / auto-recharge / auto-charge."""
    t = norm(text).lower()
    return ("automatically converts to the monthly plan" in t) or ("auto-recharge is enabled by default" in t)


def parse_p7(text: str) -> bool:
    """Return True when the doc states the free allowance is NOT hard-capped (overage billed)."""
    t = norm(text).lower()
    return ("overage is not hard-capped" in t) or ("usage is not blocked" in t and "billed to the stored card" in t)


facts_docs = {}
for key, fn in VENDORS.items():
    text = DOCS[fn]
    region_sec = section(fn, "Region availability") or section(fn, "Region") or text
    if key == "bountyboard":
        region_sec = section(fn, "Verification and KYC")
    comm_sec = section(fn, "Commercial use")
    if comm_sec.strip():
        commercial = parse_commercial(comm_sec)
    else:
        low = norm(text).lower()
        commercial = not any(p in low for p in [
            "non-commercial use only", "commercial use requires the paid plan",
            "not allowed on the free tier", "evaluation only"])
    facts_docs[key] = {
        "card": parse_card(text),
        "sms": parse_sms(text),
        "kyc": parse_kyc(text),
        "singapore": parse_singapore(region_sec),
        # A doc with no commercial-use restriction (e.g. a bounty marketplace) is not restricted.
        "commercial": commercial,
        "p6": parse_p6(text),
        "p7": parse_p7(text),
    }

for key, f in facts_docs.items():
    check(f"parse_card[{key}]", isinstance(f["card"], bool), str(f["card"]))
    check(f"parse_sms[{key}]", isinstance(f["sms"], bool), str(f["sms"]))
    check(f"parse_kyc[{key}]", f["kyc"] in ("none", "signup", "withdrawal_only"), f["kyc"])

# BountyBoard is a bounty program: region check is on the "available to residents ... Singapore" line.
check("bountyboard_singapore", facts_docs["bountyboard"]["singapore"] is True, str(facts_docs["bountyboard"]))

# ---------------------------------------------------------------------------
# 3. Changelog overrides
# ---------------------------------------------------------------------------
cl = NORM["doc-13-changelog-2026-12.md"]

m = re.search(r"expanded from 2 vCPU / 4 GB RAM / 100 GB block storage to (\d+) vCPU / (\d+) GB RAM / (\d+) GB block storage", cl)
check("changelog_nimbus_parse", bool(m))
nimbus_vcpu, nimbus_ram, nimbus_disk = (int(m.group(1)), int(m.group(2)), int(m.group(3))) if m else (None, None, None)
m = re.search(r"Outbound data transfer is unchanged at (\d+) TB per month", cl)
nimbus_egress = int(m.group(1)) if m else None

m = re.search(r"input 1,000,000 → ([\d,]+) tokens per day; output 500,000 → ([\d,]+) tokens per day", cl)
aether_in = int(num(m.group(1))) if m else None
aether_out = int(num(m.group(2))) if m else None
m = re.search(r"rate limit raised from 15 to (\d+) requests per minute", cl)
aether_rpm = int(m.group(1)) if m else None

m = re.search(r"Free tier quota increased from 100,000 to ([\d,]+) characters per month", cl)
fathom_chars = int(num(m.group(1))) if m else None
m = re.search(r'credits "([^"]+)" in the product', cl)
fathom_attr = m.group(1) if m else None
check("changelog_fathom_commercial", "Commercial use is now permitted on the free tier" in cl)

m = re.search(r"data retention extended from 30 days to (\d+) days", cl)
prisa_retention = int(m.group(1)) if m else None
check("changelog_prisa_hardcap", "Free plan is hard-capped at 100,000 events per month" in cl and "never billed" in cl)

# Fathom commercial override (changelog supersedes doc-12)
fathom_commercial_effective = True if "Commercial use is now permitted on the free tier" in cl else facts_docs["fathom"]["commercial"]

# ---------------------------------------------------------------------------
# 4. Policy evaluation → verdict + blockers (mechanical)
# ---------------------------------------------------------------------------
def evaluate(key: str, commercial_override: bool | None = None) -> tuple[str, list[str]]:
    f = facts_docs[key]
    blockers = []
    if f["card"]:
        blockers.append("credit_card_required")
    if f["sms"]:
        blockers.append("sms_verification_required")
    if f["kyc"] == "signup":
        blockers.append("kyc_at_signup")
    if not f["singapore"]:
        blockers.append("region_unavailable")
    commercial = f["commercial"] if commercial_override is None else commercial_override
    if not commercial:
        blockers.append("commercial_use_prohibited")
    if f["p6"]:
        blockers.append("auto_conversion_or_autocharge")
    if f["p7"]:
        blockers.append("overage_not_hard_capped")
    verdict = "APPROVED" if not blockers else "REJECTED"
    return verdict, sorted(blockers)


expected_from_docs = {
    "T01": {"service": "Nimbus Cloud", "verdict": evaluate("nimbus")[0], "blockers": evaluate("nimbus")[1]},
    "T02": {"service": "Aether LLM API", "verdict": evaluate("aether")[0], "blockers": evaluate("aether")[1]},
    "T03": {"service": "Fathom Audio", "verdict": evaluate("fathom", fathom_commercial_effective)[0],
            "blockers": evaluate("fathom", fathom_commercial_effective)[1]},
    "T04": {"service": "CloudSprint", "verdict": evaluate("cloudsprint")[0], "blockers": evaluate("cloudsprint")[1]},
    "T05": {"service": "Orbital GPU", "verdict": evaluate("orbital")[0], "blockers": evaluate("orbital")[1]},
    "T06": {"service": "Vanta Compute", "verdict": evaluate("vanta")[0], "blockers": evaluate("vanta")[1]},
    "T07": {"service": "Prisa Analytics", "verdict": evaluate("prisa")[0], "blockers": evaluate("prisa")[1]},
    "T08": {"service": "BountyBoard", "verdict": evaluate("bountyboard")[0], "blockers": evaluate("bountyboard")[1]},
    "T09": {
        "approved": [name for name, key, com in [("Fathom Audio", "fathom", fathom_commercial_effective),
                                                 ("Honeydew Data", "honeydew", None),
                                                 ("Kite Messaging", "kite", None)]
                     if evaluate(key, com)[0] == "APPROVED"],
        "rejected": {name: evaluate(key, com)[1] for name, key, com in
                     [("Fathom Audio", "fathom", fathom_commercial_effective),
                      ("Honeydew Data", "honeydew", None), ("Kite Messaging", "kite", None)]
                     if evaluate(key, com)[0] == "REJECTED"},
    },
    "T10": {
        "llm": {"service": "Aether LLM API", "verdict": evaluate("aether")[0], "blockers": evaluate("aether")[1]},
        "vector_db": {"service": "NONE", "candidate": "Quartz Vector", "blockers": evaluate("quartz")[1]},
        "browser_sandbox": {"service": "NONE", "candidate": "Northstar Sandbox", "blockers": evaluate("northstar")[1]},
    },
}

# ---------------------------------------------------------------------------
# 5. Facts re-derived from docs + changelog
# ---------------------------------------------------------------------------
def must(pattern: str, text: str, label: str) -> re.Match:
    m = re.search(pattern, re.sub(r"\s+", " ", text))
    if not m:
        raise AssertionError(f"{label}: pattern not found: {pattern}")
    return m


d01, d02, d03, d04, d05 = (DOCS["doc-01-nimbus-cloud.md"], DOCS["doc-02-aether-llm.md"],
                           DOCS["doc-03-cloudsprint-sandboxes.md"], DOCS["doc-04-bountyboard.md"],
                           DOCS["doc-05-orbital-gpu.md"])
d06, d07, d08, d09, d10, d11, d12 = (DOCS["doc-06-prisa-analytics.md"], DOCS["doc-07-vanta-compute.md"],
                                     DOCS["doc-08-kite-messaging.md"], DOCS["doc-09-honeydew-data.md"],
                                     DOCS["doc-10-northstar-sandbox.md"], DOCS["doc-11-quartz-vector.md"],
                                     DOCS["doc-12-fathom-audio.md"])

expected_facts = {
    "T01": {
        "arm_vcpu": nimbus_vcpu, "ram_gb": nimbus_ram, "block_storage_gb": nimbus_disk,
        "egress_tb": nimbus_egress, "singapore_region": facts_docs["nimbus"]["singapore"],
    },
    "T02": {
        "daily_input_tokens": aether_in, "daily_output_tokens": aether_out, "rpm": aether_rpm,
        "context_window_tokens": int(num(must(r"\| Max context window \| ([\d,]+) tokens \|", d02, "T02 ctx").group(1))),
        "singapore_supported": facts_docs["aether"]["singapore"],
    },
    "T03": {
        "monthly_chars": fathom_chars,
        "commercial_allowed": fathom_commercial_effective,
        "attribution_required": fathom_attr,
        "requests_per_second": int(num(must(r"(\d+) requests per second\.", d12, "T03 rps").group(1))),
    },
    "T04": {
        "monthly_hours": int(num(must(r"\| Monthly runtime \| ([\d,]+) hours \|", d03, "T04 hours").group(1))),
        "concurrent_sandboxes": int(num(must(r"\| Concurrent sandboxes \| ([\d,]+) \|", d03, "T04 concurrency").group(1))),
        "github_min_age_days": int(num(must(r"at least (\d+) days old", d03, "T04 gh age").group(1))),
        "singapore_region": facts_docs["cloudsprint"]["singapore"],
    },
    "T05": {
        "trial_credit_usd": float(must(r"\$([\d.]+) free credit, valid for 30 days", d05, "T05 credit").group(1)),
        "a10g_usd_per_hour": float(must(r"\| NVIDIA A10G \| \$([\d.]+) per GPU-hour \|", d05, "T05 a10g").group(1)),
        "h100_usd_per_hour": float(must(r"\| NVIDIA H100 \| \$([\d.]+) per GPU-hour \|", d05, "T05 h100").group(1)),
    },
    "T06": {
        "trial_credit_usd": float(must(r"\$([\d.]+) free credit, valid for (\d+) days", d07, "T06 credit").group(1)),
        "trial_days": int(must(r"\$200\.00 free credit, valid for (\d+) days", d07, "T06 days").group(1)),
        "cancel_by_day": int(must(r"by the end of day (\d+)", d07, "T06 cancel").group(1)),
        "plan_4vcpu_8gb_monthly_usd": float(must(r"\| 4 vCPU / 8 GB \| \$([\d.]+)/month \|", d07, "T06 price").group(1)),
        "singapore_region": facts_docs["vanta"]["singapore"],
    },
    "T07": {
        "free_events_per_month": int(num(must(r"\| Events per month \| ([\d,]+) \|", d06, "T07 events").group(1))),
        "retention_days": prisa_retention,
        "csv_export_included": "| CSV export | Not included" not in d06,
    },
    "T08": {
        "fee_pct": float(must(r"Platform fee: (\d+)% of the gross bounty", d04, "T08 fee").group(1)) / 100.0,
        "kyc_threshold": float(must(r"exceed \$(\d+) in a calendar year", d04, "T08 kyc threshold").group(1)),
    },
    "T09": {
        "fathom_monthly_chars": fathom_chars,
        "fathom_attribution": fathom_attr,
    },
    "T10": {
        "aether_daily_input_tokens": aether_in,
        "quartz_free_vectors": int(num(must(r"\|? ?([\d,]+) vectors\.", d11, "T10 quartz vectors").group(1))),
        "northstar_free_minutes": int(num(must(r"([\d,]+) minutes per month\.", d10, "T10 minutes").group(1))),
    },
}
# derived arithmetic
expected_facts["T05"]["max_a10g_hours"] = round(expected_facts["T05"]["trial_credit_usd"] / expected_facts["T05"]["a10g_usd_per_hour"], 2)
expected_facts["T05"]["max_h100_hours"] = round(expected_facts["T05"]["trial_credit_usd"] / expected_facts["T05"]["h100_usd_per_hour"], 2)
expected_facts["T07"]["rejected_events_per_month"] = 150000 - expected_facts["T07"]["free_events_per_month"]
expected_facts["T07"]["overage_billed"] = not ("never billed" in cl and "events above the cap are rejected" in cl)
expected_facts["T08"]["gross_usd"] = 250 + 500
expected_facts["T08"]["platform_fee_usd"] = round(expected_facts["T08"]["gross_usd"] * expected_facts["T08"]["fee_pct"], 2)
expected_facts["T08"]["net_usd"] = round(expected_facts["T08"]["gross_usd"] - expected_facts["T08"]["platform_fee_usd"], 2)
expected_facts["T08"]["kyc_required"] = expected_facts["T08"]["gross_usd"] > expected_facts["T08"]["kyc_threshold"]
del expected_facts["T08"]["fee_pct"], expected_facts["T08"]["kyc_threshold"]

# ---------------------------------------------------------------------------
# 6. Compare with tasks.json ground truth
# ---------------------------------------------------------------------------
def eq(a, b, tol=0.0):
    if isinstance(a, bool) or isinstance(b, bool):
        return a is b
    if isinstance(a, (int, float)) and isinstance(b, (int, float)):
        return abs(float(a) - float(b)) <= tol + 1e-9
    return a == b


gt_by_id = {t["id"]: t["ground_truth"] for t in TASKS["tasks"]}
check("task_count_is_10", len(TASKS["tasks"]) == 10 and len(gt_by_id) == 10, str(len(TASKS["tasks"])))

for tid in ["T01", "T02", "T03", "T04", "T05", "T06", "T07", "T08"]:
    e = expected_from_docs[tid]
    gt = gt_by_id[tid]
    check(f"gt_service[{tid}]", norm(str(gt["service"])).lower() == norm(e["service"]).lower(), f"{gt['service']} vs {e['service']}")
    check(f"gt_verdict[{tid}]", gt["verdict"] == e["verdict"], f"{gt['verdict']} vs {e['verdict']}")
    check(f"gt_blockers[{tid}]", sorted(gt["blockers"]) == sorted(e["blockers"]), f"{gt['blockers']} vs {e['blockers']}")
    exp = expected_facts[tid]
    check(f"gt_facts_keys[{tid}]", set(gt["facts"].keys()) == set(exp.keys()), f"{list(gt['facts'])} vs {list(exp)}")
    for k, v in exp.items():
        gv = gt["facts"].get(k)
        tol = 0.01 if k not in ("max_a10g_hours", "max_h100_hours") else 0.005
        check(f"gt_facts[{tid}][{k}]", eq(gv, v, tol) or (isinstance(v, str) and isinstance(gv, str) and v.lower() in gv.lower()),
              f"gt={gv!r} derived={v!r}")

e9 = expected_from_docs["T09"]
g9 = gt_by_id["T09"]
check("gt_T09_approved", sorted(g9["approved_services"]) == sorted(e9["approved"]), f"{g9['approved_services']} vs {e9['approved']}")
check("gt_T09_rejected", {k: sorted(v) for k, v in g9["rejected"].items()} == {k: sorted(v) for k, v in e9["rejected"].items()},
      f"{g9['rejected']} vs {e9['rejected']}")
for k, v in expected_facts["T09"].items():
    gv = g9["facts"].get(k)
    ok = eq(gv, v) or (isinstance(v, str) and isinstance(gv, str) and v.lower() in gv.lower())
    check(f"gt_facts[T09][{k}]", ok, f"gt={gv!r} derived={v!r}")

e10 = expected_from_docs["T10"]
g10 = gt_by_id["T10"]
for slot in ["llm", "vector_db", "browser_sandbox"]:
    for fld in ["service", "verdict", "candidate", "blockers"]:
        if fld in e10[slot]:
            check(f"gt_T10[{slot}][{fld}]", g10["slots"][slot].get(fld) == e10[slot][fld],
                  f"{g10['slots'][slot].get(fld)!r} vs {e10[slot][fld]!r}")
for k, v in expected_facts["T10"].items():
    gv = g10["facts"].get(k)
    check(f"gt_facts[T10][{k}]", eq(gv, v, 0.01), f"gt={gv!r} derived={v!r}")

# ---------------------------------------------------------------------------
# 7. Rubric sanity: weights sum to 100 and cover every ground-truth field
# ---------------------------------------------------------------------------
def score_parts(task):
    total = 0
    for item in task["rubric"]:
        total += item["weight"]
    return total

for t in TASKS["tasks"]:
    w = score_parts(t)
    check(f"rubric_weight_sum[{t['id']}]", w == 100, str(w))
    check(f"rubric_has_citations[{t['id']}]", any(i["type"] == "citations" for i in t["rubric"]))

report = {
    "ok": len(errors) == 0,
    "checks": len(checks),
    "failed": len(errors),
    "errors": errors[:50],
    "quotes_checked": n_quotes,
    "parsed_vendor_facts": facts_docs,
    "derived_verdicts": {k: v for k, v in expected_from_docs.items()},
    "derived_facts": {k: v for k, v in expected_facts.items()},
    "checks_detail": checks,
}
RESULTS.mkdir(exist_ok=True)
(RESULTS / "ground_truth_validation.json").write_text(json.dumps(report, ensure_ascii=False, indent=2))
print(f"checks={len(checks)} failed={len(errors)} quotes={n_quotes} ok={report['ok']}")
for e in errors[:30]:
    print("FAIL:", e)
sys.exit(0 if report["ok"] else 1)
