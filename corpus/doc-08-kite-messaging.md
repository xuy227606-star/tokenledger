# Kite Messaging — SMS / OTP API

- Doc ID: doc-08-kite-messaging
- Publisher: Kite Messaging
- Last reviewed: 2026-11-25

## Free trial

- 500 messages per month.
- Rate limit: 1 message per second.
- The free trial supports sandbox/test numbers only (US test numbers).

## Signup and verification

- Phone number (SMS) verification required at signup: Yes.
- Credit card: not required.
- KYC: not required.

## Region and sender rules

- US and Canada: A2P 10DLC registration required (2–3 weeks, $4 one-time fee).
- Singapore: Sender ID registration required, 5 business days.
- The free trial can only send to US test numbers; live sending in Singapore requires the paid
  plan.

## Commercial use

The free trial is for evaluation only; commercial use requires the paid plan.
## Pricing reference

| Plan | Monthly price | Included messages |
|---|---|---|
| Free trial | $0 | 500 |
| Pay-as-you-go | $0.008 per message | none |
| Volume | $49/month | 10,000 |

## FAQ

- *Can I send to my own number in Singapore during the trial?* No — the free trial is restricted
  to US test numbers.
- *How long does 10DLC registration take?* Typically 2–3 weeks.
- *Is two-factor authentication supported?* Yes, via the /v1/otp endpoint on the paid plan.
