#!/usr/bin/env python3
"""Generate the 2x and 3x distractor corpus packs used for the scale-curve test.

Core corpus = 14 docs (doc-01..doc-14). Pack 2 adds 14 unrelated vendor docs (docs 15-28) and
pack 3 adds another 14 (docs 29-42). They are synthetic, deterministic, and intentionally cover
categories the 10 benchmark tasks never ask about (email API, queue, CI, etc.) so the scale test
measures context-size scaling rather than topic confusion.

Run: python3 scripts/gen_scale_packs.py
"""
from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PACK_DIR = ROOT / "corpus" / "scale_packs"

# Each entry: (slug, vendor, category, headline free tier lines, signup line, region line,
#              commercial line, billing line, faq)
PACK2 = [
    ("doc-15-postmarker-email", "Postmarker", "Transactional Email API",
     ["3,000 emails per month", "1 custom sending domain", "90-day message log"],
     "Email verification only; no credit card; no SMS; no KYC.",
     "Global, including Singapore.", "Allowed on the free tier.",
     "Hard cap at 3,000 emails per month; extra sends are refused until the next month. Paid: $15/month for 50,000 emails.",
     "Emails are sent from shared IP pools; dedicated IPs require the Scale plan."),
    ("doc-16-queuebee", "QueueBee", "Managed Job Queue",
     ["100,000 jobs per month", "3 queues", "7-day job retention"],
     "GitHub OAuth; no credit card; no SMS; no KYC.",
     "us-east-1 and eu-west-1 only; no Singapore region.", "Allowed on the free tier.",
     "Hard cap at 100,000 jobs; producers receive HTTP 429 beyond the cap. Paid: $0.40 per 100,000 jobs.",
     "Scheduled and delayed jobs are supported on all plans."),
    ("doc-17-forgeci", "ForgeCI", "Hosted CI Runners",
     ["2,000 build minutes per month", "2 concurrent runners", "4 vCPU / 8 GB runners"],
     "GitHub App install; no credit card; no SMS; no KYC.",
     "Global, including Singapore.", "Allowed on the free tier.",
     "Hard cap at 2,000 minutes per month. Paid: $0.008 per minute, prepaid credits only.",
     "Public repositories get unlimited minutes on the free plan."),
    ("doc-18-binbucket", "BinBucket", "S3-Compatible Object Storage",
     ["10 GB storage", "20 GB egress per month", "1 bucket token"],
     "Credit card required for identity verification; no SMS; no KYC.",
     "ap-southeast-1 (Singapore), us-east-1, eu-west-1.", "Allowed.",
     "Free tier is hard-capped at 10 GB; uploads above the cap are refused. Paid: $0.02 per GB-month.",
     "S3-compatible API; presigned URLs expire after 7 days."),
    ("doc-19-tickcron", "TickCron", "Cron Job Scheduler",
     ["50 cron jobs", "500 executions per month", "60-second minimum interval"],
     "Email only; no credit card; no SMS; no KYC.",
     "Global.", "Allowed on the free tier.",
     "Executions stop at 500 per month (hard cap). Paid: $5/month for 10,000 executions.",
     "Jobs time out after 300 seconds on every plan."),
    ("doc-20-formpress", "Formpress", "Form Builder & Submissions",
     ["100 submissions per month", "3 forms", "CSV export included"],
     "Email only; no credit card; no SMS; no KYC.",
     "Global, including Singapore.", "Allowed on the free tier.",
     "Hard cap at 100 submissions per month; the form shows a limit message. Paid: $9/month for 5,000 submissions.",
     "Spam protection uses a built-in honeypot and optional captcha."),
    ("doc-21-lumenfind", "LumenFind", "Full-Text Search API",
     ["50,000 documents", "10,000 queries per month", "Shared search cluster"],
     "Credit card required; no SMS; no KYC.",
     "us-east-1 and eu-central-1 only.", "Allowed on the free tier.",
     "Hard cap at 10,000 queries per month. Paid: $29/month for 200,000 queries.",
     "Typo tolerance and faceting are available on every plan."),
    ("doc-22-fastcache", "FastCache", "Managed Redis Cache",
     ["250 MB memory", "1 database instance", "100 concurrent connections"],
     "Credit card required; no SMS; no KYC.",
     "us-east-1, eu-west-1, ap-southeast-1 (Singapore).", "Allowed on the free tier.",
     "Hard cap at 250 MB; eviction policy allkeys-lru once full. Paid: $15/month for 1 GB.",
     "Daily snapshots are paid-plan only; free instances are not persisted."),
    ("doc-23-drainlog", "DrainLog", "Log Aggregation",
     ["1 GB ingested per month", "7-day search window", "2 sources"],
     "Email only; no credit card; no SMS; no KYC.",
     "Global, including Singapore.", "Allowed on the free tier.",
     "Ingestion is refused beyond 1 GB per month (hard cap). Paid: $0.30 per GB ingested.",
     "Alerts and webhooks are available on the free plan."),
    ("doc-24-edgeglide", "EdgeGlide", "Global CDN",
     ["50 GB transfer per month", "1 site", "Shared SSL certificate"],
     "Email only; no credit card; no SMS; no KYC.",
     "Global edge including Singapore.", "Allowed on the free tier.",
     "Hard cap at 50 GB transfer per month; requests return 509 once exceeded. Paid: $0.05 per GB.",
     "Custom domains require a CNAME record; apex domains are supported via ALIAS."),
    ("doc-25-nameshield", "NameShield", "Authoritative DNS",
     ["3 zones", "100 records per zone", "1M queries per month"],
     "Email only; no credit card; no SMS; no KYC.",
     "Global anycast including Singapore.", "Allowed on the free tier.",
     "Queries above 1M per month are served but throttled to 10 qps. Paid: $5/month per zone.",
     "DNSSEC and ALIAS records are supported on all plans."),
    ("doc-26-flagpole", "FlagPole", "Feature Flags",
     ["50,000 flag evaluations per month", "3 projects", "2 seats"],
     "Email only; no credit card; no SMS; no KYC.",
     "Global, including Singapore.", "Allowed on the free tier.",
     "Hard cap at 50,000 evaluations per month. Paid: $12 per seat per month.",
     "Percentage rollouts and user targeting are included on the free plan."),
    ("doc-27-statuslane", "StatusLane", "Status Page Hosting",
     ["1 status page", "5 components", "30-day incident history"],
     "Email only; no credit card; no SMS; no KYC.",
     "Global, including Singapore.", "Allowed on the free tier.",
     "No overage billing on the free tier; paid $10/month adds custom domain and subscribers.",
     "Subscriber email notifications are limited to 100 subscribers on the free plan."),
    ("doc-28-errortrace", "ErrorTrace", "Error Tracking",
     ["5,000 events per month", "1 project", "30-day retention"],
     "Email only; no credit card; no SMS; no KYC.",
     "Global, including Singapore.", "Allowed on the free tier.",
     "Events above 5,000 per month are dropped (hard cap). Paid: $26/month for 100,000 events.",
     "Source maps and release tagging are supported on all plans."),
]

PACK3 = [
    ("doc-29-pulsewatch", "PulseWatch", "Uptime Monitoring",
     ["10 monitors", "1-minute check interval", "3-month history"],
     "Email only; no credit card; no SMS; no KYC.",
     "Global, including Singapore.", "Allowed on the free tier.",
     "Hard cap at 10 monitors; no overage billing. Paid: $10/month for 50 monitors.",
     "HTTP, TCP and ICMP checks are supported on every plan."),
    ("doc-30-inkform-pdf", "InkForm", "PDF Generation API",
     ["500 PDFs per month", "3 templates", "10 MB per file"],
     "Email only; no credit card; no SMS; no KYC.",
     "Global, including Singapore.", "Allowed on the free tier.",
     "Hard cap at 500 PDFs per month. Paid: $19/month for 10,000 PDFs.",
     "Templates use HTML + CSS; custom fonts are supported."),
    ("doc-31-scanwise", "ScanWise", "OCR API",
     ["1,000 pages per month", "20 languages", "JPEG and PDF input"],
     "Credit card required; no SMS; no KYC.",
     "us-east-1 and eu-west-1 only.", "Allowed on the free tier.",
     "Hard cap at 1,000 pages per month. Paid: $0.50 per 100 pages.",
     "Handwriting support is available only on the paid plan."),
    ("doc-32-voicebox-stt", "VoiceBox", "Speech-to-Text API",
     ["5 hours of audio per month", "8 languages", "16 kHz mono input"],
     "Email only; no credit card; no SMS; no KYC.",
     "Global, including Singapore.", "Non-commercial use only on the free tier; commercial use requires Standard ($15/month for 50 hours).",
     "Hard cap at 5 hours per month. Diarization is Standard-plan only.",
     "Batch transcription is asynchronous and results are kept for 48 hours."),
    ("doc-33-pixelfarm", "PixelFarm", "Image Resizing CDN",
     ["5,000 transforms per month", "10 GB origin transfer", "WebP and AVIF output"],
     "Email only; no credit card; no SMS; no KYC.",
     "Global edge including Singapore.", "Allowed on the free tier.",
     "Hard cap at 5,000 transforms per month. Paid: $0.02 per 1,000 transforms.",
     "Signed URLs are supported on all plans."),
    ("doc-34-geoquest", "GeoQuest", "Geocoding & Maps API",
     ["2,500 geocodes per month", "1,000 static maps per month", "5 req/s rate limit"],
     "Credit card required; no SMS; no KYC.",
     "Global, including Singapore.", "Allowed on the free tier.",
     "Requests above the monthly allowance return HTTP 429 (hard cap). Paid: $0.40 per 1,000 geocodes.",
     "Reverse geocoding counts against the same quota."),
    ("doc-35-paybox-sandbox", "PayBox Sandbox", "Payments Sandbox",
     ["Unlimited test-mode transactions", "5 test cards", "Webhook tester"],
     "Email + SMS verification required; no credit card; KYC required only for live-mode activation.",
     "Global, including Singapore.", "Allowed in sandbox mode.",
     "Sandbox is free; live mode is priced at 2.9% + $0.30 per transaction.",
     "Sandbox payouts are simulated and cannot be withdrawn."),
    ("doc-36-gatepost", "GatePost", "Authentication & SSO",
     ["10,000 monthly active users", "2 social login providers", "1 organization"],
     "Email only; no credit card; no SMS; no KYC.",
     "Global, including Singapore.", "Allowed on the free tier.",
     "Hard cap at 10,000 MAU; additional logins are refused. Paid: $49/month for 50,000 MAU.",
     "Passkeys and TOTP are included on the free tier."),
    ("doc-37-hookline", "HookLine", "Webhooks Infrastructure",
     ["10,000 deliveries per month", "3 endpoints", "3-day replay window"],
     "Email only; no credit card; no SMS; no KYC.",
     "Global, including Singapore.", "Allowed on the free tier.",
     "Hard cap at 10,000 deliveries per month. Paid: $9/month for 200,000 deliveries.",
     "Automatic retries use exponential backoff for up to 24 hours."),
    ("doc-38-brickhouse", "Brickhouse", "Serverless Data Warehouse",
     ["10 GB storage", "5 hours of query compute per month", "1 warehouse"],
     "Credit card required; no SMS; no KYC.",
     "us-east-1 and eu-west-1 only.", "Allowed on the free tier.",
     "Queries stop at 5 compute-hours per month (hard cap). Paid: $0.25 per compute-hour.",
     "SQL dialect is PostgreSQL-compatible."),
    ("doc-39-flowline-etl", "FlowLine", "ETL & Workflow Orchestration",
     ["50 runs per month", "5 connectors", "1,000 task executions per month"],
     "GitHub OAuth; no credit card; no SMS; no KYC.",
     "Global, including Singapore.", "Allowed on the free tier.",
     "Hard cap at 50 runs per month. Paid: $29/month for 2,000 runs.",
     "Connector catalog includes Postgres, S3, Sheets and Slack."),
    ("doc-40-notepad-run", "Notepad Run", "Managed Notebooks",
     ["20 hours per month", "2 vCPU / 8 GB notebooks", "10 GB workspace"],
     "GitHub OAuth; no credit card; no SMS; no KYC.",
     "Global, including Singapore.", "Allowed on the free tier.",
     "Notebooks stop at 20 hours per month (hard cap). Paid: $0.09 per hour.",
     "Scheduled notebook runs are available on the paid plan."),
    ("doc-41-keykeep", "KeyKeep", "Secrets Manager",
     ["100 secrets", "5 environments", "Audit log 7 days"],
     "Email only; no credit card; no SMS; no KYC.",
     "Global, including Singapore.", "Allowed on the free tier.",
     "Hard cap at 100 secrets. Paid: $8/month for 1,000 secrets.",
     "Secret rotation reminders are supported on the free plan."),
    ("doc-42-repo-vault", "RepoVault", "Container Registry",
     ["5 GB storage", "10,000 pulls per month", "1 private repository set"],
     "Email only; no credit card; no SMS; no KYC.",
     "Global, including Singapore.", "Allowed on the free tier.",
     "Pulls beyond 10,000 per month are throttled to 1 req/s. Paid: $12/month for 100 GB.",
     "Image scanning is available on all plans."),
]


def render(idx: int, e: tuple) -> str:
    slug, vendor, cat, free_lines, signup, region, commercial, billing, faq = e
    bullet = "\n".join(f"- {line}" for line in free_lines)
    first = free_lines[0].split(" ")[0] if free_lines else "limited"
    return f"""# {vendor} — {cat} Free Tier

- Doc ID: {slug}
- Publisher: {vendor}
- Last reviewed: 2026-11-14
- Category: {cat}

## Summary

{vendor} provides a {cat.lower()} aimed at small teams and independent developers. The free tier
is designed for evaluation and light production use, with published limits rather than a trial
clock. This document is part of the Team Atlas vendor catalog and is reviewed before any adoption
decision.

## Free tier

{bullet}

## Signup and verification

- {signup}

## Region availability

- {region}

## Commercial use

- {commercial}

## Limits and billing

- {billing}
- No payment method is stored on the free tier unless the signup section says otherwise.
- Quota counters reset on the first day of each calendar month at 00:00 UTC.

## Plan comparison

| Plan | Price | Highlights |
|---|---|---|
| Free | $0 | {first} allowance |
| Pro | See billing section | Higher limits, priority support |
| Team | Custom | SSO, audit log, dedicated capacity |

## FAQ

- {faq}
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
"""



def main() -> None:
    manifest = {"pack2": [], "pack3": []}
    for pack, items in (("pack2", PACK2), ("pack3", PACK3)):
        d = PACK_DIR / pack
        d.mkdir(parents=True, exist_ok=True)
        for i, e in enumerate(items, start=1):
            fn = f"{e[0]}.md" if not e[0].endswith(".md") else e[0]
            path = d / fn
            path.write_text(render(i, e))
            manifest[pack].append(fn)
    (PACK_DIR / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")
    print(f"pack2={len(manifest['pack2'])} pack3={len(manifest['pack3'])} docs written to {PACK_DIR}")


if __name__ == "__main__":
    main()
