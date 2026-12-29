# Nimbus Cloud — Always Free Compute Tier

- Doc ID: doc-01-nimbus-cloud
- Publisher: Nimbus Cloud Documentation
- Last reviewed: 2026-11-20
- Note: later changes are listed in doc-13-changelog-2026-12.md and supersede the values below.

## Summary

Nimbus Cloud offers an always-free ARM compute tier aimed at small research workloads, CI jobs and
lightweight self-hosted services. No trial clock is attached to the offer: the tier is billed at $0
for as long as the account stays within the listed allowances.

## Free tier specifications (as published 2026-11-20)

| Resource | Always Free allowance |
|---|---|
| ARM compute | 2 vCPU (Ampere A1) |
| Memory | 4 GB RAM |
| Block storage | 100 GB |
| Outbound data transfer | 10 TB per month |
| Regions | us-east-1, eu-central-1, ap-southeast-1 (Singapore) |

## Signup and verification

- Credit card required: Yes. A payment card is required for identity verification; a temporary
  $1.00 authorization hold is placed and released within 7 days.
- SMS verification: Not required.
- KYC: Not required.

## Commercial use

Permitted on the always-free tier, including paid client work and resale of hosted services.

## Limits and billing

The always-free tier is hard-capped: once an allowance is exhausted, new resources of that type are
refused until the next month, or until the account is upgraded. Overage is never billed
automatically. Upgrading to paid shapes requires an explicit confirmation and a separate paid plan.

## Operational notes

- Always-free instances may be reclaimed after 7 consecutive days of zero CPU usage. Stopped
  instances keep their boot disk for 30 days.
- The Singapore region (ap-southeast-1) has been available since 2025-03-01 and has the same
  free-tier allowances as the other regions.
- Free-tier accounts are limited to a single tenancy and cannot open support tickets.
## Paid reference rates

| Shape | On-demand price |
|---|---|
| ARM A1 (per vCPU-month) | $3.20 |
| Block storage (per GB-month) | $0.08 |
| Extra outbound transfer (per TB) | $9.00 |

Upgrading is irreversible without opening a support ticket, and paid resources are billed hourly.

## FAQ

- *Can I attach more than one block volume to a free instance?* Yes, up to 2 volumes, within the
  100 GB total allowance.
- *Does idle reclamation delete my data?* No — the boot disk is retained for 30 days after
  reclamation, then deleted.
- *Are IPv4 addresses included?* One public IPv4 address per free instance is included at no
  charge; additional addresses are $3.00 per month.
