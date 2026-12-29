# Fathom Audio — Text-to-Speech API

- Doc ID: doc-12-fathom-audio
- Publisher: Fathom Audio
- Last reviewed: 2026-11-08
- Note: later changes are listed in doc-13-changelog-2026-12.md and supersede the values below.

## Free tier (as published 2026-11-08)

- 100,000 characters per month.
- 3 requests per second.
- 12 standard voices.
- Generated audio files are stored for 24 hours.

## Signup and verification

- Email only; no credit card; no SMS; no KYC.

## Region availability

Global, including Singapore.

## Commercial use

Not allowed on the free tier (personal and evaluation use only). Commercial use requires the
Standard plan ($18/month, 500,000 characters per month).

## Limits and billing

- Free tier is hard-capped at 100,000 characters per month; requests beyond the cap return HTTP 429.
## Voice catalog

- 12 standard voices across English (US, UK, SG), Mandarin, Malay and Tamil.
- Speaking-rate and pitch controls are available on all voices.
- Streaming output uses chunked HTTP; WebSocket streaming is Standard-plan only.

## FAQ

- *Are the voices licensed for commercial use?* On the free tier audio is personal and evaluation
  only; commercial rights come with the Standard plan.
- *Can I clone a voice?* Voice cloning is Standard-plan only.
- *How are characters counted?* Every character sent in the text field, including punctuation and
  spaces.
