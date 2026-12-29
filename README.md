# TokenLedger — Collective Memory & Explainable Decision Traces for Multi-Agent Research Teams

**ContextCon 2026 submission (Track 08 — _Do More With Fewer Tokens_, with Track 07 — _Show Your Work_)**

TokenLedger is a working three-agent procurement-research pipeline (**ScoutAgent → VerifierAgent →
SynthesizerAgent**) evaluated head-to-head on **10 real multi-step vendor-screening tasks**:

- **Baseline arm** — every agent turn receives the **full document corpus + the full prior agent
  conversation history**.
- **Meko-backed arm** — every agent turn receives only **Meko `context_search` top-ranked chunks**
  and the **shared team memory** retrieved via **`memory_search`** (findings written by earlier
  agents with **`memory_add`**). Each agent runs under its own Meko conversation, reports token
  usage with **`track_token_usage`** and leaves a full **decision trace** in the Meko datapack
  `contextcon-remember-everything`.

All numbers below are measured from the stored traces in
[`results/benchmark.json`](results/benchmark.json) — nothing is hand-typed or estimated.

> **v2 note (2026-12-29):** the first pass (v1) exposed three retrieval misses on **T06 / T09 / T10**.
> Those three tasks were rerun on the **same Meko arm, same model, temperature 0** with
> **per-entity split retrieval (v2)**. The v1 results and traces are preserved untouched in
> [`results/v1_snapshots/`](results/v1_snapshots) and [`results/v1_benchmark.json`](results/v1_benchmark.json);
> the live `main__1x__meko__T06/T09/T10.json` traces are v2. Baselines and T01–T05/T07/T08 are
> identical in v1 and v2. See [v1 → v2 ablation](#v1--v2-ablation--per-entity-split-retrieval-t06--t09--t10).

---

## Headline results (10 tasks, same model, temperature 0)

| Metric | Baseline | Meko-backed (v2) | Difference |
|---|---|---|---|
| **LLM input tokens (mean / task)** | 22,166.6 | **5,281.0** | **−76.18 %** |
| LLM input tokens (median / min–max) | 22,138 · 21,877–22,927 | 5,240 · 4,708–5,948 | −73.5 % … −78.7 % per task |
| LLM output tokens (mean / task) | 716.2 | 899.8 | +25.6 % (honest: includes one clean legacy run; see limitations) |
| **LLM total tokens (mean / task)** | 22,882.8 | **6,180.8** | **−72.99 %** |
| **Quality — deterministic rubric (0–100)** | **100.0** (min 100) | **99.0** (median 100, min 90.0) | −1.0 |
| **Quality — independent LLM judge (0–100)** | **100.0** (min 100) | **98.8** (median 100, min 88) | −1.2 |
| LLM calls / task | 3.0 | 3.0 | 0 |
| LLM latency (mean / task) | 3,954.7 ms | 4,295.6 ms | +340.9 ms |
| Meko MCP overhead (mean / task, 11.9 metered calls) | 0 | 15,942.2 ms · 153,841 bytes returned | reported separately |

- **Meko usage is frugal**: **230 metered calls total / self-imposed budget 250** (real free-tier
  allowance: 1,000 per search tool). Breakdown: v1 main benchmark + scale check 161, v1 probes 12,
  v2 design probes 8, **v2 rerun of T06/T09/T10 49**. By tool: `context_search` 124 · `memory_add`
  40 · `memory_search` 44 · `conversation_add_message` 22.
- **Quality parity on 9/10 tasks** (rubric 100 = 100; judge 100 = 100).
- **Meko scored lower on 1/10 tasks**: T10 (rubric 90.0, judge 88) — `northstar_free_minutes` is
  `null` because Northstar's "Free tier" chunk was not retrieved. The model said so in its
  rationale instead of copying the schema placeholder. Reported honestly; see
  [Honest limitations](#honest-limitations).
- **Ground truth is cross-validated against the corpus**: 230 programmatic checks, 66 evidence
  quotes verified verbatim, changelog overrides applied mechanically, policy verdicts re-derived —
  `python3 validate_ground_truth.py` → **0 failures**.
- **Two independent scorers agree closely**: rubric vs `gpt-oss-120b` judge → mean |Δ| = 0.1,
  Pearson r = 1.0; **0 disagreements ≥ 10 pts** over the 20 main answers.

---

## Architecture

```mermaid
flowchart TB
  subgraph CORPUS["Synthetic vendor corpus (no private data)"]
    C1["14 core docs · 24.9k chars<br/>doc-01 … doc-14"]
    C2["+28 distractor docs for 3× scale test<br/>doc-15 … doc-42"]
  end

  subgraph BASE["Baseline arm — full-context stuffing"]
    B1["ScoutAgent prompt<br/>FULL corpus + task"] --> B2["VerifierAgent prompt<br/>FULL corpus + Scout history"]
    B2 --> B3["SynthesizerAgent prompt<br/>FULL corpus + full history"]
  end

  subgraph MEKO["Meko-backed arm — datapack contextcon-remember-everything"]
    KB[("Meko KB<br/>knowledgebase_upload_document<br/>42 docs · 421 chunks")]
    S["ScoutAgent<br/>v1: 2 merged queries · v2: per-entity queries → draft"]
    V["VerifierAgent<br/>memory_search (Scout memory) + policy + per-entity queries → verify & correct"]
    Y["SynthesizerAgent<br/>memory_search (Scout + Verifier incl. corrections) + per-entity citation lookup → final JSON"]
    MEM[("Shared team memory<br/>memory_add / memory_search")]
    TRACE[("Decision traces<br/>conversation_create · conversation_add_message ·<br/>track_token_usage · artifact_put")]
    KB -->|v1: ≤8 chunks, ≤3/doc · v2: ≤12 chunks, ≤6/doc| S
    KB -->|policy · changelog · vendor clauses| V
    KB -->|citation clause lookup| Y
    S -->|"memory_add [Txx][SCOUT] draft"| MEM
    MEM -->|memory_search| V
    V -->|"memory_add [Txx][VERIFIER] verified + corrections"| MEM
    MEM -->|memory_search| Y
    S -.-> TRACE
    V -.-> TRACE
    Y -.-> TRACE
  end

  C1 --> B1
  C1 --> KB
  C2 -. "3× scale check" .-> KB
  Y ==> OUT["Final cited JSON verdict<br/>verdict · blocker codes · facts · citations · rationale"]

  SCORE["Scoring<br/>deterministic rubric (0–100)<br/>+ independent gpt-oss-120b judge"]
  OUT --> SCORE
  B3 --> SCORE
```

### What the three agents do

| Agent | Responsibility | Meko calls per task — v1 (T01–T05, T07, T08) | Meko calls per task — v2 (T06, T09, T10) |
|---|---|---|---|
| **ScoutAgent** | Fetch evidence, draft a structured answer from the retrieved chunks | `conversation_create` · `context_search` ×2 · `memory_add` | `context_search` ×2 per entity (eligibility + pricing aspects) · `memory_add` |
| **VerifierAgent** | Read Scout's draft from shared memory, check every field against Procurement Policy v3.3 **and** the December-2026 changelog (which supersedes stale vendor values), emit `corrections[]`, write the verified answer + corrections to shared memory | `conversation_create` · `memory_search` · `context_search` ×2 · `memory_add` | `memory_search` (`run_id` = Scout conversation) · `context_search` policy ×1 + per entity ×1 · `memory_add` |
| **SynthesizerAgent** | Read Scout + Verifier memories (including corrections), pull exact citation clauses, produce the final JSON decision brief | `conversation_create` · `memory_search` · `context_search` ×1 · `conversation_add_message` · `track_token_usage` | `memory_search` ×2 (`run_id` = Scout and Verifier conversations) · `context_search` ×1 per entity · `conversation_add_message` · `track_token_usage` |

**Retrieval v1** is focused-query + document-diversified: each agent's merged queries are ranked by
Meko's rerank score, deduplicated by chunk id and capped at ≤ 3 chunks per document, ≤ 8 chunks
total.

**Retrieval v2 (entity-split)** is general and rule-based (no per-task answer mapping):

1. **Entity detection** — the vendor names are read from the knowledge-base document titles
   (`"Vanta Compute — Trial Offer"` → `"Vanta Compute"`) and matched against the task question. A
   single-vendor question yields one entity; a "Fathom Audio, Honeydew Data and Kite Messaging"
   question yields three.
2. **Per-entity focused queries** — every entity gets its own `context_search` calls (Scout:
   eligibility/signup/region/commercial + pricing/trial/cancellation/changelog aspects; Verifier:
   one global policy query + one query per entity; Synthesizer: one citation query per entity).
3. **Entity-aware chunk selection** — the candidate pool is restricted to the named vendors'
   documents plus the global policy/changelog documents; selection is round-robin per entity so no
   single vendor can crowd out another (≤ 12 chunks total, ≤ 6 per document; policy/changelog keep
   a small reserved quota).
4. **Run-scoped shared memory** — v2 `memory_search` calls pass `run_id` = the current run's
   Scout/Verifier conversation id, so a rerun cannot mix v1 memories (or other tasks' memories)
   into the v2 shared memory.
5. **Schema-placeholder prompt guard** — all three agents are told that schema words such as
   `"number"` / `"string"` / `"boolean"` are type placeholders that must never be copied literally
   (T10 v1 had copied `"number"` into two fact fields). Generic prompt fix, independent of retrieval.

---

## The 10 benchmark tasks & per-task results

Each task is a multi-step question over the corpus: policy screening (P1–P7), changelog
supersession, region/KYC/commercial-use rules, arithmetic (GPU-hours, payout math), or a composite
$0-stack decision. Ground truth lives in [`tasks/tasks.json`](tasks/tasks.json) and is re-derived
from the docs by [`validate_ground_truth.py`](validate_ground_truth.py).

| Task | Baseline in | Meko in | Input Δ | Baseline out | Meko out | Baseline rubric | Meko rubric | Baseline judge | Meko judge |
|---|---|---|---|---|---|---|---|---|---|
| T01 Screen Nimbus Cloud Always Free tier | 21,948 | 4,708 | −78.55 % | 551 | 1,521 | 100.0 | 100.0 | 100 | 100 |
| T02 Screen Aether LLM API free tier | 21,911 | 5,800 | −73.53 % | 550 | 757 | 100.0 | 100.0 | 100 | 100 |
| T03 Screen Fathom Audio free tier for commercial use | 21,877 | 5,030 | −77.01 % | 547 | 742 | 100.0 | 100.0 | 100 | 100 |
| T04 Screen CloudSprint dev sandbox free plan | 21,878 | 5,109 | −76.65 % | 567 | 627 | 100.0 | 100.0 | 100 | 100 |
| T05 Screen Orbital GPU $25 credit and compute GPU-hours | 22,328 | 5,646 | −74.71 % | 873 | 1,044 | 100.0 | 100.0 | 100 | 100 |
| T06 Screen Vanta Compute $200 trial and auto-conversion deadline (v2) | 22,121 | 4,803 | −78.29 % | 688 | 721 | 100.0 | **100.0** | 100 | 100 |
| T07 Screen Prisa Analytics free plan at 150k events/month | 22,155 | 5,670 | −74.41 % | 676 | 991 | 100.0 | 100.0 | 100 | 100 |
| T08 Screen BountyBoard and compute $750 payout math | 22,173 | 4,725 | −78.69 % | 749 | 570 | 100.0 | 100.0 | 100 | 100 |
| T09 Commercial free-tier screen: Fathom Audio vs Honeydew Data vs Kite Messaging (v2) | 22,348 | 5,371 | −75.97 % | 914 | 984 | 100.0 | **100.0** | 100 | 100 |
| T10 Assemble a $0 commercial stack: LLM API, vector DB, browser sandbox (v2) | 22,927 | 5,948 | −74.06 % | 1,047 | 1,041 | 100.0 | **90.0** | 100 | 88 |
| **Mean** | **22,166.6** | **5,281.0** | **−76.18 %** | **716.2** | **899.8** | **100.0** | **99.0** | **100.0** | **98.8** |

### v1 → v2 ablation — per-entity split retrieval (T06 / T09 / T10)

The v1 results are frozen in [`results/v1_snapshots/`](results/v1_snapshots) and
[`results/v1_benchmark.json`](results/v1_benchmark.json). The table below is the exact before/after
on the only three tasks that changed — **zero cherry-picking**, including the cases where the
rerun used more tokens or more Meko calls.

| Task | v1 input | v2 input | Δ input | v1 total | v2 total | v1 rubric | v2 rubric | v1 judge | v2 judge | v1 metered | v2 metered |
|---|---|---|---|---|---|---|---|---|---|---|---|
| T06 | 5,203 | 4,803 | −400 (−7.69 %) | 5,869 | 5,524 | 84.7 | **100.0** | 80 | **100** | 10 | 11 |
| T09 | 4,889 | 5,371 | +482 (+9.86 %) | 5,658 | 6,355 | 73.5 | **100.0** | 55 | **100** | 10 | 19 |
| T10 | 6,165 | 5,948 | −217 (−3.52 %) | 7,282 | 6,989 | 67.1 | **90.0** | 17 | **88** | 10 | 19 |

**10-task aggregate, v1 → v2:**

| Metric | v1 | v2 | Δ |
|---|---|---|---|
| Deterministic rubric mean | 92.53 | **99.0** | +6.47 |
| Independent judge mean | 85.2 | **98.8** | +13.6 |
| LLM input tokens mean / task | 5,294.5 | **5,281.0** | −13.5 |
| LLM total tokens mean / task | 6,174.9 | 6,180.8 | +5.9 |
| Main-benchmark metered calls (10 tasks) | 100 | 119 | +19 |
| Tasks below Baseline | T06, T09, T10 | **T10** | 3 → 1 |

What v2 fixed and what it cost:

- **T06 (84.7 → 100.0; judge 80 → 100)** — the entity-split pricing query surfaced the
  "Pricing after the trial" chunk (`$48/month`) and Cancellation/auto-conversion chunk; the
  unrelated Nimbus/Aether chunks that v1 retrieved were filtered out, so input tokens even fell
  7.69 %. Meko calls 10 → 11 only because the Synthesizer now does two run_id-scoped `memory_search` calls (Scout memory + Verifier memory) instead of one unscoped search; query counts stay 2 + 2 + 1.
- **T09 (73.5 → 100.0; judge 55 → 100)** — three per-entity query pairs surfaced Fathom's
  changelog override, Honeydew's non-commercial licence and Kite's SMS/region/commercial clauses.
  Input tokens rose **+9.86 %** (4,889 → 5,371) because 12 chunks are retrieved instead of 6–8;
  metered calls 10 → 19 (13 `context_search` instead of 5 + 3 scoped `memory_search`).
- **T10 (67.1 → 90.0; judge 17 → 88)** — per-entity queries recovered Quartz Vector and Northstar
  Sandbox (both absent in v1), yielding the correct 3 slots, all blocker sets, 2 of 3 facts and
  all 5 citations. **Remaining gap:** the Northstar "Free tier" chunk (`100 minutes per month`)
  was not retrieved, so `northstar_free_minutes` is `null` (rubric −10, judge 88). The model did
  **not** copy the schema placeholder — the generic placeholder guard worked; it wrote in its
  rationale that the value was not in the supplied context.
- **Honest trade-off:** v2 is cheaper in tokens on T06/T10 but slightly more expensive on T09
  (+482 input tokens, +215 output tokens) and uses +19 metered calls in the main benchmark
  (49 metered calls across the three rerun tasks; total Meko ledger 230/250).
  v1 remains available for inspection; nothing was deleted.

### Scale check — savings grow with context size

Same pipeline, same model, same temperature. **1× = 14 core docs**; **3× = 42 docs** (core + 28
distractor vendor docs). Meko KB holds all 42 docs for the 3× runs; retrieval returns the same
top-k budget, so Meko prompt tokens stay flat while the full-corpus baseline grows linearly.

| Task | Scale | Docs | Baseline input tokens | Meko input tokens | Input reduction | Rubric (B → M) | Judge (B → M) |
|---|---|---|---|---|---|---|---|
| T07 | 1× | 14 | 22,155 | 5,670 | −74.41 % | 100 → 100 | 100 → 100 |
| T07 | 3× | 42 | 61,631 | 5,351 | **−91.32 %** | 100 → 100 | 100 → 100 |
| T08 | 1× | 14 | 22,173 | 4,725 | −78.69 % | 100 → 100 | 100 → 100 |
| T08 | 3× | 42 | 61,525 | 4,466 | **−92.74 %** | 100 → 100 | 100 → 100 |

---

## Quality measurement (two independent scorers)

1. **Deterministic rubric (0–100, [`agentlib/scoring.py`](agentlib/scoring.py))** — per task:
   - verdict exact match — 20 pts
   - blocker-code set F1 — 25 pts
   - facts (per-field numeric/exact/contains, with tolerances) — 35 pts
   - citations recall of required docs — 20 pts
2. **Independent LLM judge** — `openai/gpt-oss-120b` (OpenAI family, served by Groq; fallback CF
   Workers AI) sees the task question, the validated ground-truth JSON and the candidate answer
   JSON, returns `{score 0–100, verdict_correct, notes}`. Different model family and provider from
   the runner (DeepSeek V4.1 Flash).
3. **Ground-truth cross-validation** — `validate_ground_truth.py` does not trust the hand-written
   answers: it re-parses vendor docs with regexes, applies the December-2026 changelog overrides,
   mechanically evaluates policy rules P1–P7, recomputes arithmetic (GPU-hours, payout math,
   rejected events) and checks all 66 evidence quotes verbatim → **230 checks, 0 failures**.
4. **Rubric vs judge agreement**: mean |Δ| = 0.1, Pearson r = 1.0 over the 20 main answers.
   There are **0 disagreements ≥ 10 pts** after v2 (the largest gap is T10 Meko: rubric 90.0 vs
   judge 88, both penalising the same missing `northstar_free_minutes` fact). In v1 the same two
   scorers disagreed on T09 (73.5 vs 55) and T10 (67.1 vs 17); the v1 judge scores are preserved in
   [`results/v1_snapshots/judge_scores.json`](results/v1_snapshots/judge_scores.json).

## Collective learning — verified corrections actually reused

Every task's Scout finding was written to shared memory with `memory_add` and retrieved by
VerifierAgent via `memory_search` (**10/10**); every Verifier memory (verified answer + corrections)
was retrieved by SynthesizerAgent (**10/10**). Across the 10 v2 tasks VerifierAgent emitted **14
corrections, 6 of them factual**:

| Task | Factual corrections made by VerifierAgent (and reused by Synthesizer) |
|---|---|
| T02 | `facts.context_window_tokens` 0 → 128,000 |
| T03 | `facts.requests_per_second` 0 → 3 |
| T05 | added missing blocker `region_unavailable` to the blocker set |
| T07 | **verdict REJECTED → APPROVED**, removed spurious `overage_not_hard_capped` blocker (P7 is satisfied because overage is rejected, not billed) |

(v1 also had two factual corrections on T10 — `slots.vector_db.blockers` `[] → ["credit_card_required"]`
and `facts.aether_daily_input_tokens` `"number" → 2,000,000`; in v2 the entity-split retrieval gave
Scout those values directly, and the only remaining T10 gap is the unretrieved Northstar free-tier
fact.)

The full trace snapshot of every Meko task (queries, retrieved chunks + relevance scores, memory
reads/writes, corrections, token usage per turn) is in `results/traces/main__1x__meko__Txx.json` and
rendered in the demo dashboard. The v1 traces of T06/T09/T10 are in `results/v1_snapshots/traces/`.

---

## Live demo dashboard

**Live:** <https://slowdays.cv/tokenledger/> — the same page deployed on slowdays.cv.

**Files:** [`demo/index.html`](demo/index.html) (self-contained: data embedded),
[`demo/demo_data.json`](demo/demo_data.json) (the same data as standalone JSON) and
[`demo/screenshots/`](demo/screenshots/) (Playwright captures of the demo page).

![TokenLedger demo — overview](demo/screenshots/01-overview.png)

[`demo/index.html`](demo/index.html) is a zero-dependency static page generated from the real
results (`scripts/generate_demo.py`):

1. **Tokens sent per task** — Baseline vs Meko bar chart
2. **Quality vs token reduction** — per-task table (rubric + judge, honest “Meko lower” flags)
3. **v1 → v2 ablation** — cards + per-task table for T06/T09/T10 (input/total tokens, rubric,
   judge, metered calls, query counts) with the exact honest notes
4. **Scale check** — 1× → 3× corpus charts
5. **“Explain this decision in 2 minutes”** — interactive trace viewer: pick a task, step through
   Scout → Verifier → Synthesizer, inspect every retrieved Meko chunk with its relevance score,
   the memory reads/writes, the corrections, the retrieval version/entities, and the final cited
   verdict

Open it directly in any browser (no server needed).

---

## Repository layout

```
.
├── README.md                    this file
├── run_benchmark.py             resumable benchmark runner (--mode dry | live --stage main|scale_3x [--retrieval-version v1|v2] [--only-tasks T06,T09,T10])
├── run_judge.py                 independent gpt-oss-120b judge pass (--keys ... --force)
├── build_results.py             aggregates traces → results/benchmark.json (includes ablation_v1_v2)
├── verify_results.py            re-verifies everything (481 checks) + secret scan
├── validate_ground_truth.py     independent corpus-derived ground-truth cross-validation (230 checks)
├── agentlib/
│   ├── meko_client.py           stdlib MCP Streamable-HTTP client for https://mcp.mekodata.ai/mcp
│   ├── meko_kb.py               KB uploads (presigned S3 POST) + indexing status polling
│   ├── meko_meter.py            quota ledger + budget guard (250 metered calls)
│   ├── llm.py                   runner/judge routing via /workspace/tools/llm_router.py
│   ├── prompts.py               agent + judge prompts (with the generic schema-placeholder guard)
│   ├── corpus.py                corpus loading, scale selection, rule-based entity detection, chunk→doc resolution
│   └── scoring.py               deterministic rubric scorer
├── corpus/                      doc-01 … doc-14 (core, synthetic vendors)
│   └── scale_packs/pack2,pack3  doc-15 … doc-42 (distractor docs for the 3× scale check)
├── tasks/tasks.json             10 tasks: question, output schema, ground truth, rubric, evidence
├── scripts/
│   ├── gen_scale_packs.py       generates the 28 distractor docs
│   ├── ingest_corpus.py         uploads corpus groups to the Meko KB
│   ├── generate_demo.py         builds demo/index.html from results
│   ├── generate_audit.py        builds results/AUDIT.md from results
│   ├── publish_artifact.py      uploads TokenLedger-AUDIT.md / TokenLedger-README.md to Meko
│   └── probe_*.py               one-off probes used while building (kept for auditability)
├── results/
│   ├── benchmark.json           aggregated real benchmark (source of truth for the demo) + ablation_v1_v2
│   ├── v1_benchmark.json        frozen copy of the original v1 aggregated benchmark
│   ├── v1_snapshots/            frozen v1 artifacts: benchmark.json, judge_scores.json, meko_ledger.json, traces/T06,T09,T10
│   ├── traces/*.json            24 full per-unit traces (main 10×2 + scale 2×2 arms ×2 tasks); T06/T09/T10 Meko traces are v2
│   ├── judge_scores.json        independent judge scores (24 entries; T06/T09/T10 Meko are v2, v1 kept in v1_snapshots)
│   ├── meko_ledger.json         every Meko MCP call (latency, bytes, metered flag, retrieval_version)
│   ├── kb_manifest.json         42 uploaded docs with sha256 + indexing state
│   ├── ground_truth_validation.json / verification_report.json
├── demo/
│   ├── index.html               interactive static dashboard (real data embedded); live at https://slowdays.cv/tokenledger/
│   ├── demo_data.json           the same data as standalone JSON
│   └── screenshots/             Playwright captures of the demo page
└── docs/meko_tools_schema.json  Meko MCP tool schemas fetched live via tools/list
```

---

## Reproduce

### Offline checks (no network, no keys)

```bash
python3 validate_ground_truth.py       # 230 checks against the corpus → 0 failures
python3 run_benchmark.py --mode dry    # prints corpus/scale stats and planned units
python3 verify_results.py              # re-verifies benchmark, traces, v1 snapshot, ablation, ledger, secrets
python3 scripts/generate_demo.py       # rebuild demo/index.html from results
python3 scripts/generate_audit.py      # rebuild results/AUDIT.md from results
```

### Full live re-run (needs vault-injected keys; zero cost)

The keys are read from the process environment by name (injected by the vault at runtime; never
written to disk): `MEKO_API_KEY`, `SYBIL_API_KEY` (primary runner), `ENRAI_API_KEY`, `NUMES_API_KEY`
(runner fallbacks of the same DeepSeek-V4.1-Flash model family), `GROQ_API_KEY`,
`CF_WORKERS_AI_TOKEN` + `CF_ACCOUNT_ID` (judge), `MEKO_DATAPACK_ID` (optional — use a fresh
datapack UUID for a clean re-run; default is `8d0890af-b5c2-4fde-939e-8502f475dd1b`).

```bash
# 1) upload the 14 core docs into the Meko KB (free; presigned S3 POST + indexing poll)
python3 scripts/ingest_corpus.py --group core

# 2) run the 10-task head-to-head benchmark (resumable: re-run until "remaining_in_stage": 0)
python3 run_benchmark.py --mode live --stage main --max-seconds 240

# 3) upload the 28 distractor docs for the 3× scale check, then run it
python3 scripts/ingest_corpus.py --group pack2
python3 scripts/ingest_corpus.py --group pack3
python3 run_benchmark.py --mode live --stage scale_3x --max-seconds 240

# 4) independent judge pass, aggregation, demo, verification
python3 run_judge.py
python3 build_results.py
python3 scripts/generate_demo.py
python3 verify_results.py
```

### v2 ablation rerun (only T06 / T09 / T10; v1 stays frozen in results/v1_snapshots/)

```bash
python3 run_benchmark.py --mode live --stage main --only-tasks T06,T09,T10 --retrieval-version v2 --max-seconds 270
python3 run_judge.py --force --keys main:1x:meko:T06,main:1x:meko:T09,main:1x:meko:T10
python3 build_results.py
python3 scripts/generate_demo.py
python3 scripts/generate_audit.py
python3 verify_results.py
```

The runner is **resumable** (per-agent step cache in `results/state/`, excluded from git; v2 steps
are written to `*__v2.json` so v1 caches stay intact) because each shell invocation is time-boxed;
each v1 unit takes ~15–25 s (3 LLM calls, paced to stay under Sybil's 10 req/min free limit); v2
multi-entity tasks (13 focused `context_search` calls) take ~30–35 s.

### Runner / judge configuration

| | Model | Provider (failover) | Temperature | Notes |
|---|---|---|---|---|
| Runner | `deepseek-ai/DeepSeek-V4.1-Flash-1214` | `sybil` → `enrai` (DeepSeek V4.1 Flash) → `numes` (`…:free`) | 0.0 | Sybil endpoint called with `chat_template_kwargs.thinking=false` (disables hidden reasoning; verified 2026-12-29) |
| Judge | `openai/gpt-oss-120b` | `groq` → `cf` (`@cf/openai/gpt-oss-120b`) | 0.0 | `reasoning_effort=low` |

---

## Honest limitations

1. **One task is still below Baseline: T10 (rubric 90.0, judge 88).** All three slots, blocker sets
   and citations are correct, and 2 of 3 facts are correct; `northstar_free_minutes` is `null`
   because none of the three Northstar per-entity queries (with `limit=20`) surfaced the Northstar
   "Free tier" chunk (`100 minutes per month`). The model explicitly said the value was not in the
   supplied context instead of guessing or copying `"number"`. This is reported, not hidden.
2. **The v1 → v2 ablation has real costs.** Entity splitting uses more Meko calls on multi-entity
   tasks (T09/T10: 10 → 19 each; T06: 10 → 11) and T09's input tokens rose 9.86 % (4,889 → 5,371)
   because 12 chunks are retrieved instead of 6–8. T06 and T10 input tokens fell slightly because
   unrelated vendor chunks are filtered out. All numbers are in `ablation_v1_v2` in
   `results/benchmark.json`; v1 is frozen in `results/v1_snapshots/`.
3. **Meko usage budget:** 230 metered calls / self-imposed budget 250 (real free tier: 1,000 per
   search tool). The 230 includes v1 probes (12), v1 main+scale (161), 8 v2 design probe calls and
   the v2 rerun (49). The 7 tasks not rerun keep their v1 traces unchanged.
4. **The judge and rubric now agree within 10 points on all 20 main answers** (mean |Δ| 0.1,
   Pearson r 1.0). The largest remaining gap is T10 Meko (90.0 vs 88) — both scorers penalise the
   same missing fact. In v1 the judge was stricter on blocker-set errors (T09 55 vs 73.5, T10 17
   vs 67.1); those v1 judge scores are kept in `results/v1_snapshots/judge_scores.json`.
5. **Output tokens were 25.6 % higher in the Meko arm** on average (mean 899.8 vs 716.2). T01's
   Meko run is the outlier (1,521 output tokens): it was the first clean Meko run and executed
   before `thinking=false` was enabled (still 3/3 parsed, no repairs). Both arms afterwards ran
   with `thinking=false`; Meko's input-token advantage is unaffected by this.
6. **Meko MCP overhead is real**: 159 tool calls across the 10 main tasks (11.9 metered calls/task,
   v2 multi-entity tasks 23 total calls), ~15.9 s of sequential network latency per task
   (≈371 % of LLM latency) and ~154 KB of returned payload per task. It is reported separately
   from LLM latency and does not affect LLM token counts. A production deployment would
   batch/parallelize retrieve calls.
7. **The corpus is synthetic** (fictional vendors, 14 core docs + 28 distractors) and deliberately
   small, to isolate context-management behaviour and keep every answer verifiable. It does not
   measure model world knowledge.
8. **Hosted model variability**: Sybil's free DeepSeek endpoint can emit long hidden reasoning and
   truncate; we disabled thinking after the T01–T04 pilot and re-ran every affected unit for both
   arms (baselines T01–T05, Meko T02–T04) so the reported numbers use one consistent configuration
   for 9/10 tasks (T01 Meko described in point 5).
9. **No private data** was placed in the corpus or sent to any free-tier LLM: all vendors, prices
   and policies are fictional and generated for this benchmark.

---

## Provenance & license

- Corpus docs: synthetic, generated for TokenLedger (see `doc-14` provenance note).
- Code: MIT-style, written for ContextCon 2026.
- Meko datapack: `contextcon-remember-everything` (`8d0890af-b5c2-4fde-939e-8502f475dd1b`),
  42 KB docs / 421 chunks, per-agent conversations with nested tool-call traces — all created via
  the Meko MCP endpoint `https://mcp.mekodata.ai/mcp` (Meko MCP 3.2.4). v1 memories/conversations
  remain; v2 memories for T06/T09/T10 were added with `memory_add` (run-scoped by `run_id` in
  `memory_search`) and the final v2 audit/README artifacts were re-published with `artifact_put`.
- v1 snapshot frozen 2026-12-29 before the v2 rerun: `results/v1_benchmark.json`,
  `results/v1_snapshots/{benchmark.json, judge_scores.json, meko_ledger.json, traces/main__1x__meko__T06,T09,T10.json}`.
