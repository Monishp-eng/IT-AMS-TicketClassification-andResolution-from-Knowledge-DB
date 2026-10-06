"""Classification — Groq call #1 (plan Section 6.3). Prompt is logged in prompts.md."""
import json
import re

from app.modules.pipeline.groq_client import chat_json

PROMPT_VERSION = "v1"

SYSTEM_PROMPT = """You are an IT service desk triage assistant. Classify the user's ticket into exactly ONE category and ONE subcategory from this list (JSON):
{categories}

Rules:
- Choose ONLY from the list above. Copy the category and subcategory names exactly.
- Error code prefixes are strong hints: AUTH=Access, PERF=Performance, BATCH=Batch Job, API=Interface, DATA=Data.
- If the ticket is vague, pick the most likely pair and lower your confidence.
- confidence is a number from 0 to 1.
- reason is ONE short sentence explaining the choice.

Respond with JSON only:
{{"category": "...", "subcategory": "...", "confidence": 0.0, "reason": "..."}}"""

# Used only when the model returns a pair that is not in the list.
FALLBACK_HINTS: dict[tuple[str, str], list[str]] = {
    ("Access", "Login failure"): ["login", "log", "sign", "session", "sso", "auth"],
    ("Access", "Password reset"): ["password", "reset", "locked", "forgot"],
    ("Access", "Permission denied"): ["permission", "denied", "access", "role", "forbidden"],
    ("Performance", "Slow response"): ["slow", "lag", "loading", "freez", "spinner"],
    ("Performance", "Timeout"): ["timeout", "timed", "times", "hangs", "504"],
    ("Batch Job", "Job failed"): ["job", "batch", "failed", "run", "overnight", "nightly"],
    ("Batch Job", "Job delayed"): ["delayed", "waiting", "stuck", "late", "queue"],
    ("Interface", "API error"): ["api", "gateway", "integration", "service", "upload"],
    ("Interface", "File transfer failed"): ["file", "transfer", "sftp", "bank"],
    ("Data", "Incorrect data"): ["wrong", "incorrect", "mismatch", "off", "garbled"],
    ("Data", "Missing records"): ["missing", "disappeared", "found", "record"],
}


def _fallback_pair(text: str, pairs: list[tuple[str, str]]) -> tuple[str, str]:
    """Closest valid pair by keyword overlap; first pair if nothing matches."""
    words = set(re.findall(r"[a-z0-9]+", text.lower()))

    def score(pair):
        hints = FALLBACK_HINTS.get(pair, [])
        return sum(any(w.startswith(h) for w in words) for h in hints)

    return max(pairs, key=score)


def _match_pair(category, subcategory, pairs) -> tuple[str, str] | None:
    """Case-insensitive exact match, or a unique subcategory match."""
    cat = str(category or "").strip().lower()
    sub = str(subcategory or "").strip().lower()
    for pair in pairs:
        if pair[0].lower() == cat and pair[1].lower() == sub:
            return pair
    by_sub = [p for p in pairs if p[1].lower() == sub]
    return by_sub[0] if len(by_sub) == 1 else None


def classify(text: str, app: str | None, error_code: str | None, categories: list[dict]) -> dict:
    """Classify a ticket into category / subcategory and map it to a team.

    Returns {"category", "subcategory", "team", "confidence" (0–1), "reason"}.
    Raises GroqError (→ 502) if Groq fails twice.
    """
    pairs = [(c["category"], s) for c in categories for s in c["subcategories"]]
    teams = {c["category"]: c["team"] for c in categories}
    listing = json.dumps(
        [{"category": c["category"], "subcategories": c["subcategories"]} for c in categories]
    )
    user = f"Application: {app or 'unknown'}\nError code: {error_code or 'none'}\nTicket: {text}"

    data = chat_json(SYSTEM_PROMPT.format(categories=listing), user)

    try:
        confidence = min(1.0, max(0.0, float(data.get("confidence", 0.0))))
    except (TypeError, ValueError):
        confidence = 0.0
    reason = str(data.get("reason") or "").strip()

    pair = _match_pair(data.get("category"), data.get("subcategory"), pairs)
    if pair is None:
        pair = _fallback_pair(f"{text} {error_code or ''}", pairs)
        confidence = 0.0
        reason = f"Model returned an invalid category; fell back to keyword match. {reason}".strip()

    return {
        "category": pair[0],
        "subcategory": pair[1],
        "team": teams[pair[0]],
        "confidence": confidence,
        "reason": reason,
    }
