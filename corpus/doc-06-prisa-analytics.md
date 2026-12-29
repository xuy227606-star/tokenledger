# Prisa Analytics — Free & Paid Plans

- Doc ID: doc-06-prisa-analytics
- Publisher: Prisa Analytics
- Last reviewed: 2026-11-10
- Note: later changes are listed in doc-13-changelog-2026-12.md and supersede the values below.

## Free plan (as published 2026-11-10)

| Item | Free |
|---|---|
| Events per month | 100,000 |
| Data retention | 30 days |
| Projects | 1 |
| CSV export | Not included (paid plans only) |

## Signup and verification

- Credit card: not required.
- SMS: not required.
- KYC: not required (email verification only).

## Region availability

Global, including Singapore.

## Commercial use

Allowed on all plans.

## Pricing traps

- Monthly Pro plan: $49/month for 1,000,000 events; additional events $0.60 per 1,000.
- Annual Pro plan: 12-month commitment, paid upfront, 20% discount ($470/year). The annual plan
  does not auto-renew unless a card is added.
- Free plan: events above the monthly allowance are rejected with HTTP 429 once the cap is
  reached. No card is on file, and overage is never billed on the Free plan.

## Operational notes

- The JavaScript snippet is under 8 KB gzipped.
- Data is stored in eu-central-1.
## Feature comparison

| Feature | Free | Pro Monthly ($49) | Pro Annual ($470/yr) |
|---|---|---|---|
| Events per month | 100,000 | 1,000,000 | 1,000,000 |
| Data retention | 30 days | 24 months | 24 months |
| Projects | 1 | 10 | 10 |
| CSV export | No | Yes | Yes |
| Funnels and cohorts | Basic | Advanced | Advanced |

## FAQ

- *Can I keep collecting events after the monthly cap?* No — additional events receive HTTP 429
  until the next month.
- *Does the free plan show ads in dashboards?* No.
- *Is there an API for exporting aggregated metrics?* Yes, on Free as well, rate-limited to 10
  requests per minute.
