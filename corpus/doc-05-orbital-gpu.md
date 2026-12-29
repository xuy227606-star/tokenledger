# Orbital GPU — New-Account Credit Offer

- Doc ID: doc-05-orbital-gpu
- Publisher: Orbital GPU
- Last reviewed: 2026-11-18

## Offer

- $25.00 free credit, valid for 30 days from signup.
- The credit is applied against on-demand GPU rates:

| GPU | On-demand price |
|---|---|
| NVIDIA A10G | $0.60 per GPU-hour |
| NVIDIA H100 | $2.49 per GPU-hour |

## Signup and verification

- Credit card required: Yes (the card is stored for billing).
- SMS verification: Required — a one-time code is sent to a phone number at signup.
- KYC: Required at signup — a government-issued photo ID must be uploaded before any GPU instance
  can be launched.

## Region availability

Available regions: us-east-2, us-west-2, eu-north-1. There is no APAC or Singapore region.

## Billing traps

- Auto-recharge is enabled by default. When the credit balance drops below $5, the stored card is
  automatically charged $25. Auto-recharge can only be turned off in Account → Billing after
  signup, and it is on by default for every new account.
- Once the $25 credit is exhausted, usage is not blocked: running instances continue to run and are
  billed to the stored card at on-demand rates. Overage is not hard-capped.
- After the $25 credit expires (30 days), any running instance also bills the card.

## Commercial use

Allowed.
## Instance details

- GPU instances come in 8-vCPU / 64 GB RAM shells, with 500 GB NVMe local disk.
- Startup time for an H100 instance is typically 3–6 minutes because images are cached lazily.
- SSH keys are the only supported access method; web terminals are not offered.

## FAQ

- *Can the free credit be used for storage or egress?* Credit applies to GPU-hours only; storage
  is billed at $0.04 per GB-month once the credit expires.
- *How do I disable auto-recharge?* Account → Billing → Auto-recharge must be turned off after
  signup; it is enabled by default for every new account.
- *Do you offer reserved pricing?* Yes, 1-month and 3-month reserved contracts are available on the
  paid plan only.
