# Northstar Sandbox — Browser Automation

- Doc ID: doc-10-northstar-sandbox
- Publisher: Northstar Sandbox
- Last reviewed: 2026-11-20

## Free tier

- 100 minutes per month.
- Shared IP pool.
- 4-hour maximum session length.

## Signup and verification

- Email verification only; no credit card; no SMS; no KYC.

## Region availability

Endpoints are available in the US and EU only (us-east, eu-west). Singapore gets no endpoint and
is not supported.

## Commercial use

Allowed.

## Billing

- Hard cap at 100 minutes per month: running sessions stop when the cap is reached.
- Paid usage: $0.12 per minute, prepaid credits only.
## Session details

- Each session runs a headless Chromium 126 build with a 1 vCPU / 2 GB RAM shell.
- Screenshots and downloads are stored for 3 days.
- WebSocket and CDP access are available inside the sandbox network only.

## FAQ

- *What happens at the 4-hour session limit?* The session is terminated; a new session can be
  started if minutes remain.
- *Can I choose a residential IP?* No, the free tier uses a shared datacenter IP pool.
- *Is there an APAC endpoint on the roadmap?* No public plan or waitlist exists.
