# Aether LLM API — Free Tier

- Doc ID: doc-02-aether-llm
- Publisher: Aether Labs
- Last reviewed: 2026-11-28
- Note: later changes are listed in doc-13-changelog-2026-12.md and supersede the values below.

## Free tier (as published 2026-11-28)

| Item | Free tier |
|---|---|
| Input tokens per day | 1,000,000 |
| Output tokens per day | 500,000 |
| Requests per minute (RPM) | 15 |
| Max context window | 128,000 tokens |
| Log retention | 30 days |

The daily allowance resets at 00:00 UTC. Free-tier traffic uses pooled inference capacity and may
be queued during peak hours.

## Signup and verification

- Credit card required: No.
- SMS verification: Not required.
- KYC: Not required — email verification only.

## Region availability

Global, except countries under US OFAC sanctions. Singapore is supported.

## Commercial use

Allowed on the free tier.

## Limits and billing

No payment card is stored by default. Once the daily free allowance is exhausted, requests return
HTTP 429 with error code `quota_exceeded` until the next UTC day: the free tier is hard-capped and
cannot produce a charge. Paid usage requires a separate explicit upgrade with a card.

## Endpoints and models

- `POST /v1/chat/completions` — OpenAI-compatible chat endpoint.
- `POST /v1/embeddings` — 1,536-dimension embeddings (counted against input tokens).
- Tool calling and JSON mode are supported on all free-tier models.
## Rate-limit behaviour

- Requests above the per-minute rate limit receive HTTP 429 with `retry-after` in seconds.
- The daily token allowance is consumed by prompt tokens and completion tokens separately; both
  counters reset at 00:00 UTC.
- Streaming responses count completion tokens as they are generated; cancelled streams are billed
  only for tokens already emitted.

## Data handling

- Free-tier prompts and completions are retained in logs for 30 days for abuse monitoring and are
  not used to train models.
- Zero-data-retention mode is available only on the Enterprise plan.
- An organization can have one free-tier workspace; multiple workspaces require verified billing.

## FAQ

- *Do embeddings count toward the daily input allowance?* Yes.
- *Is fine-tuning included?* No; fine-tuning is billed separately and requires a card.
