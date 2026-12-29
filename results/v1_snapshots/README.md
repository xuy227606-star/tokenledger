# v1 snapshot — before the T06 / T09 / T10 entity-split retrieval rerun (v2)

Frozen copy of the original Benchmark v1 artifacts, taken on 2026-12-29 before the v2 ablation
run. **Do not edit these files** — the ablation in `results/benchmark.json` reads v1 from here.

| File | What it is |
|---|---|
| `benchmark.json` | Full v1 benchmark aggregation (identical to `results/v1_benchmark.json`) |
| `judge_scores.json` | v1 independent judge scores (gpt-oss-120b) for all 24 traces |
| `meko_ledger.json` | v1 Meko ledger snapshot: 239 calls, 173 metered / budget 180 |
| `traces/main__1x__meko__T06.json` | v1 Meko trace for T06 (rubric 84.7, judge 80) |
| `traces/main__1x__meko__T09.json` | v1 Meko trace for T09 (rubric 73.5, judge 55) |
| `traces/main__1x__meko__T10.json` | v1 Meko trace for T10 (rubric 67.1, judge 17) |

v1 retrieval plan (for reference): 2 merged context_search queries for Scout, 2 for Verifier
(policy + merged vendor query), 1 for Synthesizer; <= 8 chunks total, <= 3 per document; no
entity splitting; unscoped memory_search.

The live `results/traces/main__1x__meko__T06,T09,T10.json` files are overwritten by the v2 rerun;
the other 7 tasks (T01-T05, T07, T08) are unchanged (v1 == v2). Baselines are unchanged.
Original resumable step caches for v1 remain under `results/state/main__1x__meko__T0{6,9}__*` and
`T10__*`; the v2 rerun writes separate `__v2.json` state files.
