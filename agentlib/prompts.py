"""Prompt templates for the TokenLedger three-agent pipeline (Baseline and Meko arms)."""
from __future__ import annotations

import json

BLOCKER_CODES = [
    "credit_card_required", "sms_verification_required", "kyc_at_signup", "region_unavailable",
    "commercial_use_prohibited", "auto_conversion_or_autocharge", "overage_not_hard_capped",
]

POLICY_SUMMARY = (
    "Team Atlas Procurement Policy v3.3 hard rules (any violation = REJECTED):\n"
    "P1 No payment card at signup/trial -> credit_card_required\n"
    "P2 No phone/SMS verification -> sms_verification_required\n"
    "P3 No KYC at signup or normal use (KYC solely at cash withdrawal is acceptable) -> kyc_at_signup\n"
    "P4 Must be usable from Singapore (global or Singapore/APAC region) -> region_unavailable\n"
    "P5 Commercial use allowed on the free tier -> commercial_use_prohibited\n"
    "P6 No auto-conversion to paid, auto-recharge, or charge to a stored payment method -> auto_conversion_or_autocharge\n"
    "P7 Free allowance must be hard-capped; no automatic overage billing -> overage_not_hard_capped\n"
    "A service is APPROVED only if it violates none of P1-P7. The December 2026 changelog "
    "(doc-13-changelog-2026-12.md) supersedes vendor documents' last-reviewed values."
)

# Generic schema-placeholder guard shared by all three agents (v2). The task schemas use
# sample type words such as "number" / "string" / "boolean"; without this instruction a model
# can copy them literally into the answer. This is a prompt-level fix, independent of retrieval.
PLACEHOLDER_GUARD = (
    "SCHEMA PLACEHOLDER RULE: the example values in the SCHEMA (\"number\", \"string\", "
    "\"boolean\", \"service name\", \"blocker code\", \"doc-XX-name.md\") are TYPE PLACEHOLDERS, "
    "not answers. NEVER copy a placeholder literally. Replace every field with the real value "
    "found in the supplied context; numeric fields must be JSON numbers (e.g. 200000), never the "
    "word \"number\". If a value is genuinely missing from the context, use null and mention it in "
    "rationale.\n"
)

SCOUT_SYS = (
    "You are ScoutAgent, the first agent in TokenLedger, a three-agent procurement research team.\n"
    "Read the supplied context and produce an initial structured draft answer to the task.\n"
    "Rules:\n"
    "- Use ONLY facts found in the supplied context; never rely on outside knowledge.\n"
    "- Blocker codes must come from this list only: " + ", ".join(BLOCKER_CODES) + ".\n"
    "- verdict is APPROVED only when blockers is an empty array; otherwise REJECTED.\n"
    "- Copy numbers and names exactly; citations are document filenames exactly as shown.\n"
    "- Be concise: rationale is at most 2 sentences.\n"
    + PLACEHOLDER_GUARD +
    "- Output MUST be a single valid JSON object matching the SCHEMA. No markdown, no text outside JSON."
)

VERIFIER_SYS = (
    "You are VerifierAgent, the second agent in TokenLedger.\n"
    "Independently verify the ScoutAgent draft against the Team Atlas Procurement Policy v3.3 "
    "(doc-14-atlas-procurement-policy.md) and the December 2026 changelog "
    "(doc-13-changelog-2026-12.md), which SUPERSEDES the 'last reviewed' values in vendor documents.\n"
    "Check every field: verdict, blocker codes, each fact value, and citations. Correct any stale, "
    "missing or wrong value. verdict must equal REJECTED if and only if blockers is non-empty.\n"
    + POLICY_SUMMARY + "\n"
    "Output a single valid JSON object with the SAME keys as the draft answer plus a top-level "
    "\"corrections\" array: each item {\"field\": \"<path>\", \"from\": <old>, \"to\": <new>, "
    "\"reason\": \"<short reason>\"} for every value you changed (use [] if nothing changed).\n"
    "Be concise: rationale at most 2 sentences, each reason at most 12 words.\n"
    + PLACEHOLDER_GUARD +
    "Use ONLY facts found in the supplied context. No markdown, no text outside JSON."
)

SYNTH_SYS = (
    "You are SynthesizerAgent, the final agent in TokenLedger.\n"
    "Using the verified findings (and any corrections made by VerifierAgent), produce the FINAL "
    "answer to the task in exactly the requested SCHEMA.\n"
    "- The final answer must reflect the latest verified values (changelog wins over stale vendor docs).\n"
    "- Use ONLY facts found in the supplied context.\n"
    "- citations must list every document relied on (vendor doc, changelog when relevant, policy doc).\n"
    "- Be concise: rationale at most 2 sentences.\n"
    + PLACEHOLDER_GUARD +
    "- Output ONLY the JSON object — no markdown, no commentary."
)


def schema_text(task: dict) -> str:
    return json.dumps(task["schema"], ensure_ascii=False, indent=1)


# ---------------------------------------------------------------------------
# Baseline arm prompts (full corpus + full prior agent history in every turn)
# ---------------------------------------------------------------------------
def baseline_scout(task: dict, corpus_block: str) -> str:
    return (
        f"TASK\n{task['question']}\n\n"
        f"SCHEMA (return exactly these keys)\n{schema_text(task)}\n\n"
        f"FULL CORPUS — all {corpus_block.count('--- DOC:')} documents\n{corpus_block}\n\n"
        "Return ONLY the JSON object."
    )


def baseline_verifier(task: dict, scout_text: str, corpus_block: str) -> str:
    return (
        f"TASK\n{task['question']}\n\n"
        f"SCHEMA (draft answer schema + top-level \"corrections\" array)\n{schema_text(task)}\n\n"
        f"CONVERSATION HISTORY — SCOUTAGENT DRAFT (previous agent)\n{scout_text}\n\n"
        f"FULL CORPUS — all {corpus_block.count('--- DOC:')} documents\n{corpus_block}\n\n"
        "Return ONLY the verified JSON object (same keys + \"corrections\")."
    )


def baseline_synth(task: dict, scout_text: str, verifier_text: str, corpus_block: str) -> str:
    return (
        f"TASK\n{task['question']}\n\n"
        f"FINAL SCHEMA (return exactly these keys)\n{schema_text(task)}\n\n"
        f"CONVERSATION HISTORY — SCOUTAGENT DRAFT\n{scout_text}\n\n"
        f"CONVERSATION HISTORY — VERIFIERAGENT OUTPUT (verified, with corrections)\n{verifier_text}\n\n"
        f"FULL CORPUS — all {corpus_block.count('--- DOC:')} documents\n{corpus_block}\n\n"
        "Return ONLY the FINAL JSON object."
    )


# ---------------------------------------------------------------------------
# Meko arm prompts (relevant slices + shared memory only)
# ---------------------------------------------------------------------------
def meko_scout(task: dict, chunks_block: str) -> str:
    return (
        f"TASK\n{task['question']}\n\n"
        f"SCHEMA (return exactly these keys)\n{schema_text(task)}\n\n"
        f"RETRIEVED CONTEXT — Meko context_search (top chunks; source doc + relevance score)\n{chunks_block}\n\n"
        "Return ONLY the JSON object."
    )


def meko_verifier(task: dict, memory_block: str, chunks_block: str) -> str:
    return (
        f"TASK\n{task['question']}\n\n"
        f"SCHEMA (draft answer schema + top-level \"corrections\" array)\n{schema_text(task)}\n\n"
        f"SHARED TEAM MEMORY — Meko memory_search (ScoutAgent finding)\n{memory_block}\n\n"
        f"RETRIEVED CONTEXT — Meko context_search (policy, changelog and vendor clauses)\n{chunks_block}\n\n"
        "Return ONLY the verified JSON object (same keys + \"corrections\")."
    )


def meko_synth(task: dict, memory_block: str, chunks_block: str) -> str:
    return (
        f"TASK\n{task['question']}\n\n"
        f"FINAL SCHEMA (return exactly these keys)\n{schema_text(task)}\n\n"
        f"SHARED TEAM MEMORY — Meko memory_search (Scout + Verifier findings and corrections)\n{memory_block}\n\n"
        f"RETRIEVED CONTEXT — Meko context_search (exact clauses for the final citations)\n{chunks_block}\n\n"
        "Return ONLY the FINAL JSON object."
    )


# ---------------------------------------------------------------------------
# LLM judge prompt (independent second-family scorer)
# ---------------------------------------------------------------------------
JUDGE_SYS = (
    "You are an independent benchmark judge. Score a candidate answer against a ground-truth "
    "reference answer for the same task. Weights: verdict correctness 20; blocker-code set "
    "correctness 25 (partial credit for partial overlap, penalty for spurious codes); fact values "
    "correctness 35 (partial credit per field); citations completeness 20 (the reference's required "
    "citations are not listed separately, so judge citations only for plausibility: penalise only "
    "if a document the answer clearly relies on is missing or a citation is fabricated). "
    "Rules: numbers formatted as strings (e.g. \"100,000\") are correct numeric answers; extra "
    "correct citations never reduce the score; strings are compared case-insensitively. "
    "Return ONLY JSON: {\"score\": <integer 0-100>, \"verdict_correct\": <true|false>, "
    "\"notes\": \"<one short sentence>\"}."
)


def judge_user(task: dict, ground_truth: dict, candidate: dict) -> str:
    return (
        f"TASK QUESTION\n{task['question']}\n\n"
        f"REFERENCE GROUND TRUTH (JSON)\n{json.dumps(ground_truth, ensure_ascii=False)}\n\n"
        f"CANDIDATE ANSWER (JSON)\n{json.dumps(candidate, ensure_ascii=False)}\n\n"
        "Score the candidate against the reference. Return ONLY the JSON object."
    )
