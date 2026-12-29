# QueueBee — Managed Job Queue Free Tier

- Doc ID: doc-16-queuebee
- Publisher: QueueBee
- Last reviewed: 2026-11-14
- Category: Managed Job Queue

## Summary

QueueBee provides a managed job queue aimed at small teams and independent developers. The free tier
is designed for evaluation and light production use, with published limits rather than a trial
clock. This document is part of the Team Atlas vendor catalog and is reviewed before any adoption
decision.

## Free tier

- 100,000 jobs per month
- 3 queues
- 7-day job retention

## Signup and verification

- GitHub OAuth; no credit card; no SMS; no KYC.

## Region availability

- us-east-1 and eu-west-1 only; no Singapore region.

## Commercial use

- Allowed on the free tier.

## Limits and billing

- Hard cap at 100,000 jobs; producers receive HTTP 429 beyond the cap. Paid: $0.40 per 100,000 jobs.
- No payment method is stored on the free tier unless the signup section says otherwise.
- Quota counters reset on the first day of each calendar month at 00:00 UTC.

## Plan comparison

| Plan | Price | Highlights |
|---|---|---|
| Free | $0 | 100,000 allowance |
| Pro | See billing section | Higher limits, priority support |
| Team | Custom | SSO, audit log, dedicated capacity |

## FAQ

- Scheduled and delayed jobs are supported on all plans.
- *How do I upgrade?* Upgrades are an explicit action in the dashboard; the free tier never
  converts automatically.
- *Can I export my data?* Yes — JSON export is available from the dashboard on every plan.
- *Where is data stored?* Data is stored in the region the workspace was created in.

## Operational notes

- Status and incident history are published on the vendor status page.
- Support is community-only on the free tier; Pro plans include email support.
- API keys can be rotated from the dashboard at any time.

## Changelog status

- No changes were published for this vendor in doc-13-changelog-2026-12.md.
