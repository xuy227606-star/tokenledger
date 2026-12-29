# BinBucket — S3-Compatible Object Storage Free Tier

- Doc ID: doc-18-binbucket
- Publisher: BinBucket
- Last reviewed: 2026-11-14
- Category: S3-Compatible Object Storage

## Summary

BinBucket provides a s3-compatible object storage aimed at small teams and independent developers. The free tier
is designed for evaluation and light production use, with published limits rather than a trial
clock. This document is part of the Team Atlas vendor catalog and is reviewed before any adoption
decision.

## Free tier

- 10 GB storage
- 20 GB egress per month
- 1 bucket token

## Signup and verification

- Credit card required for identity verification; no SMS; no KYC.

## Region availability

- ap-southeast-1 (Singapore), us-east-1, eu-west-1.

## Commercial use

- Allowed.

## Limits and billing

- Free tier is hard-capped at 10 GB; uploads above the cap are refused. Paid: $0.02 per GB-month.
- No payment method is stored on the free tier unless the signup section says otherwise.
- Quota counters reset on the first day of each calendar month at 00:00 UTC.

## Plan comparison

| Plan | Price | Highlights |
|---|---|---|
| Free | $0 | 10 allowance |
| Pro | See billing section | Higher limits, priority support |
| Team | Custom | SSO, audit log, dedicated capacity |

## FAQ

- S3-compatible API; presigned URLs expire after 7 days.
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
