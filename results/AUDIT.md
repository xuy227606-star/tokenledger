# TokenLedger — ContextCon 2026 Audit Artifact

- Generated: 2026-12-29 · as of 2026-12-29
- Datapack: `contextcon-remember-everything` (`8d0890af-b5c2-4fde-939e-8502f475dd1b`)
- Runner: deepseek-ai/DeepSeek-V4.1-Flash-1214 (temp 0) · Judge: openai/gpt-oss-120b (groq; fallback @cf/openai/gpt-oss-120b) (temp 0)
- Corpus: 14 core docs (25406 chars incl. headers) + 28 distractor docs (3x scale = 80108 chars)

## Headline results (10 tasks, Baseline vs Meko-backed)

| Metric | Baseline | Meko | Δ |
|---|---|---|---|
| Input tokens / task (mean) | 22,166.6 | 5,281.0 | −76.18% |
| Total tokens / task (mean) | 22,882.8 | 6,180.8 | −72.99% |
| Deterministic rubric (mean / median / min) | 100.0 / 100.0 / 100.0 | 99.0 / 100.0 / 90.0 | Meko lower on T10 |
| Independent judge (mean / median / min) | 100.0 / 100.0 / 100.0 | 98.8 / 100.0 / 88.0 | Meko lower on T10 |
| LLM calls / task | 3.0 | 3.0 | 0 |
| LLM latency ms / task (mean) | 3954.71 | 4295.57 | Meko MCP overhead 15942.2 ms/task |

## Per-task table

| Task | Baseline in | Meko in | Input Δ | Baseline rubric | Meko rubric | Baseline judge | Meko judge |
|---|---|---|---|---|---|---|---|
| T01 Screen Nimbus Cloud Always Free tier | 21,948 | 4,708 | −78.55% | 100.0 | 100.0 | 100 | 100 |
| T02 Screen Aether LLM API free tier | 21,911 | 5,800 | −73.53% | 100.0 | 100.0 | 100 | 100 |
| T03 Screen Fathom Audio free tier for commercial use | 21,877 | 5,030 | −77.01% | 100.0 | 100.0 | 100 | 100 |
| T04 Screen CloudSprint dev sandbox free plan | 21,878 | 5,109 | −76.65% | 100.0 | 100.0 | 100 | 100 |
| T05 Screen Orbital GPU $25 credit and compute GPU-hours | 22,328 | 5,646 | −74.71% | 100.0 | 100.0 | 100 | 100 |
| T06 Screen Vanta Compute $200 trial and auto-conversion deadline | 22,121 | 4,803 | −78.29% | 100.0 | 100.0 | 100 | 100 |
| T07 Screen Prisa Analytics free plan at 150k events/month | 22,155 | 5,670 | −74.41% | 100.0 | 100.0 | 100 | 100 |
| T08 Screen BountyBoard and compute $750 payout math | 22,173 | 4,725 | −78.69% | 100.0 | 100.0 | 100 | 100 |
| T09 Commercial free-tier screen: Fathom Audio vs Honeydew Data vs Kite Messaging | 22,348 | 5,371 | −75.97% | 100.0 | 100.0 | 100 | 100 |
| T10 Assemble a $0 commercial stack: LLM API, vector DB, browser sandbox | 22,927 | 5,948 | −74.06% | 100.0 | 90.0 | 100 | 88 |

## v1 → v2 ablation (per-entity split retrieval on T06 / T09 / T10)

| Task | v1 input | v2 input | Δ input | v1 total | v2 total | rubric (v1 → v2) | judge (v1 → v2) | v1 metered | v2 metered |
|---|---|---|---|---|---|---|---|---|---|
| T06 | 5,203 | 4,803 | -400 (-7.69%) | 5,869 | 5,524 | 84.7 → 100.0 | 80 → 100 | 10 | 11 |
| T09 | 4,889 | 5,371 | +482 (+9.86%) | 5,658 | 6,355 | 73.5 → 100.0 | 55 → 100 | 10 | 19 |
| T10 | 6,165 | 5,948 | -217 (-3.52%) | 7,282 | 6,989 | 67.1 → 90.0 | 17 → 88 | 10 | 19 |

- 10-task aggregate: rubric mean 92.53 → 99.0 (Δ +6.47) · judge mean 85.2 → 98.8 (Δ +13.60) · input tokens mean 5,294.5 → 5,281.0 (Δ -13.50) · total tokens mean 6,174.9 → 6,180.8 (Δ +5.90) · main-benchmark metered calls 100 → 119
- v1 snapshot: `results/v1_snapshots/` · `results/v1_benchmark.json` (v1 was never overwritten; only the live v2 traces of T06/T09/T10 were updated)

## Scale curve (1x vs 3x corpus)

- T07 @ 1x (14 docs): baseline 22,155 → meko 5,670 input tokens (−74.41%) · rubric 100.0 → 100.0 · judge 100 → 100
- T07 @ 3x (42 docs): baseline 61,631 → meko 5,351 input tokens (−91.32%) · rubric 100.0 → 100.0 · judge 100 → 100
- T08 @ 1x (14 docs): baseline 22,173 → meko 4,725 input tokens (−78.69%) · rubric 100.0 → 100.0 · judge 100 → 100
- T08 @ 3x (42 docs): baseline 61,525 → meko 4,466 input tokens (−92.74%) · rubric 100.0 → 100.0 · judge 100 → 100

## Collective learning (memory reuse & corrections)

- Scout memory reused by Verifier: 10/10
- Verifier memory (verified answer + corrections) reused by Synthesizer: 10/10
- Corrections emitted: 14 (6 factual) in tasks: T02×1, T03×1, T05×1, T07×3

## Verification & quota

- Ground-truth cross-validation: 230 checks, 0 failed, 66 quotes verified verbatim
- verify_results.py: 481 checks, 0 failed (ok=True)
- Meko metered calls: 230 / budget 250 (by tool: conversation_create 57, context_search 124, conversation_add_message 22, track_token_usage 21, memory_add 40, memory_search 44)
- Metered breakdown: v1_main_and_scale 161 · v1_probes 12 · v2_rerun_T06_T09_T10 49 · v2_design_probes 8 (real free-tier allowance: 1,000 per search tool)
- KB docs: 42/42 indexed
- Judge agreement: mean |Δ| 0.1 · Pearson r 1.0 · disagreements ≥10 pts: none

## Honest limitations

- One Meko task is below Baseline after v2: T10 (rubric min 90.0, judge min 88.0). T10's remaining gap is one missing fact (northstar_free_minutes null) because the Northstar 'Free tier' chunk was not retrieved; the model said so instead of copying a placeholder.
- v2 fixes all retrieval-caused errors on T06 and T09 (rubric 84.7 -> 100 and 73.5 -> 100; judge 80 -> 100 and 55 -> 100).
- T10 improves from rubric 67.1 / judge 17 to rubric 90.0 / judge 88; one fact (northstar_free_minutes) is still missing because the Northstar 'Free tier' chunk was not retrieved on any of the 3 per-entity queries. The model returned null and said so in rationale instead of copying the schema placeholder.
- Entity splitting increases Meko metered calls on multi-entity tasks (T09/T10: 10 -> 19 each because each entity gets its own context_search calls). T06 stays 2+2+1 queries and goes 10 -> 11 only because the Synthesizer now does two run_id-scoped memory_search calls (Scout memory + Verifier memory) instead of one unscoped search.
- Token cost is honest: T09 input tokens rise +9.9% (4,889 -> 5,371) because 12 chunks are retrieved instead of 6-8; T06 and T10 input tokens fall slightly (5,203 -> 4,803 and 6,165 -> 5,948) because unrelated vendor chunks are filtered out.
- Total Meko ledger: 173 metered calls in v1 + 8 v2 design probes + 49 v2 rerun calls = 230 / self-imposed budget 250 (real free tier allows 1,000 searches per tool).
- Output tokens are higher in the Meko arm on average (899.8 vs 716.2); T01's Meko run is the legacy outlier (executed before hidden-thinking was disabled on the Sybil endpoint).
- Meko MCP overhead is reported separately from LLM latency (15942.2 ms/task, 159 tool calls over 10 tasks).
- Corpus is synthetic (fictional vendors); no private data was sent to any model or Meko.
