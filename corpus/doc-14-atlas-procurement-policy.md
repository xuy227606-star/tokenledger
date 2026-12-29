# Team Atlas Procurement Policy — v3.3

- Doc ID: doc-14-atlas-procurement-policy
- Effective: 2026-12-05
- Applies to: every free tier, trial, or bounty program considered by Team Atlas (Singapore).

## Hard rules (any violation = REJECTED)

- P1 — No payment card. A service must not require a credit or debit card, or any other payment
  method, to sign up or start a trial. Blocker code: `credit_card_required`.
- P2 — No SMS verification. A service must not require phone or SMS verification. Blocker code:
  `sms_verification_required`.
- P3 — No KYC at signup or during normal use. KYC is acceptable only when it is triggered solely
  at cash withdrawal (for example, a payout above a threshold). Blocker code: `kyc_at_signup`.
- P4 — Singapore availability. The service must be usable from Singapore: either global
  availability or a Singapore/APAC region. Blocker code: `region_unavailable`.
- P5 — Commercial use allowed on the free tier. Blocker code: `commercial_use_prohibited`.
- P6 — No automatic conversion to paid, no auto-recharge, and no charge to a stored payment method
  without an explicit opt-in. Blocker code: `auto_conversion_or_autocharge`.
- P7 — Hard cap on the free allowance. Once the free quota is exhausted, usage must stop or be
  refused; overage must never be billed automatically. Blocker code: `overage_not_hard_capped`.

## Notes

- A service is APPROVED only if it violates none of P1–P7; otherwise it is REJECTED.
- Non-policy gates (for example, a minimum GitHub account age) do not by themselves trigger a
  blocker code, but they should be recorded as operational notes.
- The Team Atlas vendor watch publishes updates in doc-13-changelog-2026-12.md. The changelog
  supersedes the vendor documents' "last reviewed" values.
- Provenance: every document in this vendor pack is synthetic and was written for the TokenLedger
  benchmark; the vendors, prices and policies are fictional.
## How the screening works

1. Read the vendor's latest values (vendor document plus changelog).
2. Check each hard rule P1–P7 against those values.
3. Collect every blocker code that applies. If the list is empty the service is APPROVED; otherwise
   it is REJECTED.
4. Record non-policy gates (for example, GitHub account age) as operational notes without a
   blocker code.
5. Cite the vendor document, the changelog if a value was superseded, and this policy.

## Scope notes

- The policy applies to free tiers, trials and bounty programs only; paid plans do not require
  screening.
- A service that has both a free tier and a paid tier is judged on the free tier only if Team
  Atlas intends to use the free tier.
- Exceptions require a written waiver from the team lead and are not covered here.
