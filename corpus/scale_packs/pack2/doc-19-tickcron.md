# TickCron — Cron Job Scheduler Free Tier

- Doc ID: doc-19-tickcron
- Publisher: TickCron
- Last reviewed: 2026-11-14
- Category: Cron Job Scheduler

## Summary

TickCron provides a cron job scheduler aimed at small teams and independent developers. The free tier
is designed for evaluation and light production use, with published limits rather than a trial
clock. This document is part of the Team Atlas vendor catalog and is reviewed before any adoption
decision.

## Free tier

- 50 cron jobs
- 500 executions per month
- 60-second minimum interval

## Signup and verification

- Email only; no credit card; no SMS; no KYC.

## Region availability

- Global.

## Commercial use

- Allowed on the free tier.

## Limits and billing

- Executions stop at 500 per month (hard cap). Paid: $5/month for 10,000 executions.
- No payment method is stored on the free tier unless the signup section says otherwise.
- Quota counters reset on the first day of each calendar month at 00:00 UTC.

## Plan comparison

| Plan | Price | Highlights |
|---|---|---|
| Free | $0 | 50 allowance |
| Pro | See billing section | Higher limits, priority support |
| Team | Custom | SSO, audit log, dedicated capacity |

## FAQ

- Jobs time out after 300 seconds on every plan.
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
