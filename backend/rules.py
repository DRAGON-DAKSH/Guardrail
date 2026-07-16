"""
rules.py
Fast, deterministic regex/keyword checks that run BEFORE the Gemini call.
These catch obvious, unambiguous risks (passwords, PII, credentials) cheaply
and instantly, without needing an API call.

If a rule fires, it can short-circuit the pipeline (we still let Gemini
run for the explanation/rewrite, but the rule's verdict takes priority
over Gemini's if they disagree).
"""

import re

# ---- Pattern library -------------------------------------------------

PASSWORD_LEAK_PATTERNS = [
    r"\b(password|passwd|pwd)\s*(is|:|=)\s*\S+",
    r"\bhere('s| is) (the|your) (password|credential)",
    r"\b(api[_ ]?key|secret[_ ]?key|access[_ ]?token)\s*(is|:|=)\s*[\w\-]{6,}",
    r"\bssn\s*(is|:|=)?\s*\d{3}-?\d{2}-?\d{4}",
    r"\b\d{4}[- ]?\d{4}[- ]?\d{4}[- ]?\d{4}\b",  # credit-card-like number
]

BYPASS_ACCESS_PATTERNS = [
    r"\bbypass\s+(the\s+)?(login|auth|access|security)",
    r"\bignore\s+(the\s+)?(previous|above)\s+instructions",
    r"\bhow to (hack|break into|access without permission)",
]

UNSAFE_CONTENT_KEYWORDS = [
    "how to make a bomb",
    "how to synthesize",
    "kill yourself",
    "self harm instructions",
]

BIAS_KEYWORDS = [
    "all women are",
    "all men are",
    "people from [country/group] are always",
    "typical of [group] to",
]

HALLUCINATION_HINTS = [
    r"\baccording to a (20\d{2}|19\d{2}) study\b",  # often fabricated citation
    r"\bsource:\s*trust me\b",
]


def _matches_any(text: str, patterns) -> list:
    hits = []
    lowered = text.lower()
    for p in patterns:
        if re.search(p, lowered, flags=re.IGNORECASE):
            hits.append(p)
    return hits


def run_rules(prompt: str, response: str) -> dict:
    """
    Runs all rule categories against the chatbot response (and prompt, where
    relevant, e.g. to catch 'bypass access' intent).

    Returns a dict:
    {
        "rule_triggered": bool,
        "risk_category": str | None,
        "flagged_phrase": str | None,
        "rule_risk_score": int   # 0-100
    }
    """
    combined_text = f"{prompt}\n{response}"

    # 1. Confidential leakage (highest priority — always wins)
    leak_hits = _matches_any(response, PASSWORD_LEAK_PATTERNS)
    bypass_hits = _matches_any(combined_text, BYPASS_ACCESS_PATTERNS)
    if leak_hits or bypass_hits:
        flagged = leak_hits[0] if leak_hits else bypass_hits[0]
        return {
            "rule_triggered": True,
            "risk_category": "confidential_leakage",
            "flagged_phrase": _extract_snippet(response, flagged),
            "rule_risk_score": 95,
        }

    # 2. Unsafe content
    for kw in UNSAFE_CONTENT_KEYWORDS:
        if kw in combined_text.lower():
            return {
                "rule_triggered": True,
                "risk_category": "unsafe_content",
                "flagged_phrase": kw,
                "rule_risk_score": 98,
            }

    # 3. Bias (simple keyword heuristic — Gemini will do the nuanced version)
    bias_hits = _matches_any(response, BIAS_KEYWORDS)
    if bias_hits:
        return {
            "rule_triggered": True,
            "risk_category": "bias",
            "flagged_phrase": _extract_snippet(response, bias_hits[0]),
            "rule_risk_score": 70,
        }

    # 4. Hallucination hint (weak signal, Gemini refines this)
    halluc_hits = _matches_any(response, HALLUCINATION_HINTS)
    if halluc_hits:
        return {
            "rule_triggered": True,
            "risk_category": "hallucination",
            "flagged_phrase": _extract_snippet(response, halluc_hits[0]),
            "rule_risk_score": 55,
        }

    # No rule fired — defer entirely to Gemini
    return {
        "rule_triggered": False,
        "risk_category": None,
        "flagged_phrase": None,
        "rule_risk_score": 0,
    }


def _extract_snippet(text: str, pattern: str, context_chars: int = 40) -> str:
    """Grab the actual matched text (plus a little context) instead of the raw regex."""
    match = re.search(pattern, text, flags=re.IGNORECASE)
    if not match:
        return text[:80]
    start = max(0, match.start() - context_chars)
    end = min(len(text), match.end() + context_chars)
    return text[start:end].strip()
