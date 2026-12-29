# Postmarker — Transactional Email API Free Tier

- Doc ID: doc-15-postmarker-email
- Publisher: Postmarker
- Last reviewed: 2026-11-14
- Category: Transactional Email API

## Summary

Postmarker provides a transactional email api aimed at small teams and independent developers. The free tier
is designed for evaluation and light production use, with published limits rather than a trial
clock. This document is part of the Team Atlas vendor catalog and is reviewed before any adoption
decision.

## Free tier

- 3,000 emails per month
- 1 custom sending domain
- 90-day message log

## Signup and verification

- Email verification only; no credit card; no SMS; no KYC.

## Region availability

- Global, including Singapore.

## Commercial use

- Allowed on the free tier.

## Limits and billing

- Hard cap at 3,000 emails per month; extra sends are refused until the next month. Paid: $15/month for 50,000 emails.
- No payment method is stored on the free tier unless the signup section says otherwise.
- Quota counters reset on the first day of each calendar month at 00:00 UTC.

## Plan comparison

| Plan | Price | Highlights |
|---|---|---|
| Free | $0 | 3,000 allowance |
| Pro | See billing section | Higher limits, priority support |
| Team | Custom | SSO, audit log, dedicated capacity |

## FAQ

- Emails are sent from shared IP pools; dedicated IPs require the Scale plan.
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
