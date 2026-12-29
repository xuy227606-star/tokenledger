# GeoQuest — Geocoding & Maps API Free Tier

- Doc ID: doc-34-geoquest
- Publisher: GeoQuest
- Last reviewed: 2026-11-14
- Category: Geocoding & Maps API

## Summary

GeoQuest provides a geocoding & maps api aimed at small teams and independent developers. The free tier
is designed for evaluation and light production use, with published limits rather than a trial
clock. This document is part of the Team Atlas vendor catalog and is reviewed before any adoption
decision.

## Free tier

- 2,500 geocodes per month
- 1,000 static maps per month
- 5 req/s rate limit

## Signup and verification

- Credit card required; no SMS; no KYC.

## Region availability

- Global, including Singapore.

## Commercial use

- Allowed on the free tier.

## Limits and billing

- Requests above the monthly allowance return HTTP 429 (hard cap). Paid: $0.40 per 1,000 geocodes.
- No payment method is stored on the free tier unless the signup section says otherwise.
- Quota counters reset on the first day of each calendar month at 00:00 UTC.

## Plan comparison

| Plan | Price | Highlights |
|---|---|---|
| Free | $0 | 2,500 allowance |
| Pro | See billing section | Higher limits, priority support |
| Team | Custom | SSO, audit log, dedicated capacity |

## FAQ

- Reverse geocoding counts against the same quota.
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
