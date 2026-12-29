# CloudSprint — Dev Sandbox Free Plan

- Doc ID: doc-03-cloudsprint-sandboxes
- Publisher: CloudSprint
- Last reviewed: 2026-11-15

## Free plan

| Item | Allowance |
|---|---|
| Concurrent sandboxes | 5 |
| Resources per sandbox | 4 vCPU / 8 GB RAM |
| Monthly runtime | 50 hours |
| Idle timeout | 2 hours |

Sandboxes are ephemeral containers with a persistent 10 GB volume each.

## Signup and verification

- Signup method: GitHub OAuth.
- GitHub account age: the GitHub account must be at least 90 days old.
- Credit card required: No.
- SMS verification: Not required.
- KYC: Not required.

## Region availability

Available regions: us-west-2 and eu-west-1 only. CloudSprint does not operate an APAC or Singapore
region, and there is no waitlist for one.

## Commercial use

Allowed on the free plan.

## Limits and billing

- After 50 hours per month, sandboxes are stopped (hard cap) until the next calendar month.
- Paid plan: $0.18 per sandbox-hour, prepaid credits only; no card is stored for the free plan.

## Operational notes

- Sandboxes without a heartbeat for 2 hours are recycled automatically.
- GitHub OAuth requests read-only access to public repositories.
## Resource details

- Each sandbox ships with Docker and the standard build toolchains (Node.js 22, Python 3.12,
  Go 1.24, Rust stable).
- The persistent volume survives sandbox restarts and is deleted 7 days after the sandbox is
  destroyed.
- Outbound network is allowed on ports 80 and 443 only.

## FAQ

- *Can I run multiple sandboxes in parallel?* Up to 5 concurrently on the free plan.
- *What happens when I hit the monthly 50 hours?* Running sandboxes are stopped, and new ones
  cannot be started until the next calendar month.
- *Is the GitHub account-age check manual?* No — it is enforced automatically at OAuth callback,
  and accounts younger than 90 days see an error explaining the gate.
