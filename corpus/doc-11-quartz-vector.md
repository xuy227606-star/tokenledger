# Quartz Vector — Vector Database

- Doc ID: doc-11-quartz-vector
- Publisher: Quartz Vector
- Last reviewed: 2026-11-26

## Free tier

- 1 GB storage.
- 100,000 vectors.
- 1 collection.
- 2 GB egress per month.

## Signup and verification

- Credit card required for identity verification: Yes.
- SMS: not required.
- KYC: not required.

## Region availability

us-east-1 and eu-west-1 only. There is no Singapore or APAC region.

## Commercial use

Allowed.

## Billing

- Starter plan: $25/month for 10 GB; overage $0.25/GB.
- The free tier is hard-capped: writes are refused at 100,000 vectors.
## API details

- gRPC and REST APIs; clients for Python, TypeScript and Go.
- Cosine, dot-product and Euclidean distance metrics are supported.
- Metadata filtering is available on all plans.

## FAQ

- *What happens at the 100,000-vector cap?* Writes are refused with HTTP 429; reads keep working.
- *Are backups included?* Daily backups (7-day retention) are available on paid plans only.
- *Can I replicate across regions?* Cross-region replication requires the Business plan.
