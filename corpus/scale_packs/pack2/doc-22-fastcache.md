# FastCache — Managed Redis Cache Free Tier

- Doc ID: doc-22-fastcache
- Publisher: FastCache
- Last reviewed: 2026-11-14
- Category: Managed Redis Cache

## Summary

FastCache provides a managed redis cache aimed at small teams and independent developers. The free tier
is designed for evaluation and light production use, with published limits rather than a trial
clock. This document is part of the Team Atlas vendor catalog and is reviewed before any adoption
decision.

## Free tier

- 250 MB memory
- 1 database instance
- 100 concurrent connections

## Signup and verification

- Credit card required; no SMS; no KYC.

## Region availability

- us-east-1, eu-west-1, ap-southeast-1 (Singapore).

## Commercial use

- Allowed on the free tier.

## Limits and billing

- Hard cap at 250 MB; eviction policy allkeys-lru once full. Paid: $15/month for 1 GB.
- No payment method is stored on the free tier unless the signup section says otherwise.
- Quota counters reset on the first day of each calendar month at 00:00 UTC.

## Plan comparison

| Plan | Price | Highlights |
|---|---|---|
| Free | $0 | 250 allowance |
| Pro | See billing section | Higher limits, priority support |
| Team | Custom | SSO, audit log, dedicated capacity |

## FAQ

- Daily snapshots are paid-plan only; free instances are not persisted.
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
