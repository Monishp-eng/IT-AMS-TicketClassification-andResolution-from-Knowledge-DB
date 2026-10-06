"""Draft generation — Groq call #2 (plan Section 6.7). Prompts are logged in prompts.md."""
import json
import re

from app.modules.pipeline.groq_client import chat_json

PROMPT_VERSION = "v1"

# Stored in ai_draft for no-match tickets. Shown to the analyst only, never to the user.
WARNING_PREFIX = "Suggested draft - not from the knowledge base. Verify before sending."
LEGACY_WARNING_PREFIXES = ("⚠️ AI-suggested — not from Knowledge Base. Verify before sending.",)
NO_RELIABLE_MATCH = "NO_RELIABLE_MATCH"
SECTIONS = ("Steps", "Prerequisites", "Escalation")

GROUNDED_SYSTEM_PROMPT = """You are an IT support assistant. Answer the user's ticket using ONLY the knowledge-base articles provided.

Rules:
- Use ONLY information in the provided articles. Never add steps, commands, links or advice that are not in them.
- First write "reply": a short, friendly message to the user (1-2 sentences, no steps in it).
- Then "steps": the steps the user should follow, in order. Each step has "text" (one instruction, without numbering) and "source".
- "source" names exactly where the step comes from, in the form "KB-001 §Steps", "KB-001 §Prerequisites" or "KB-001 §Escalation".
- Only use articles that actually address this ticket. If none of them addresses the problem, respond with exactly {"status": "NO_RELIABLE_MATCH"}.
- Contradiction check: if two provided articles give conflicting instructions for THIS ticket, describe the conflict in one sentence in "contradiction"; otherwise set it to null.

Respond with JSON only:
{"status": "OK", "reply": "...", "steps": [{"text": "...", "source": "KB-001 §Steps"}], "contradiction": null}"""

SUGGESTED_SYSTEM_PROMPT = """You are an IT support assistant drafting a reply that a human support analyst will review and edit before sending. No knowledge-base article matched this ticket.

Write a polite reply to the user that:
- acknowledges the problem in one sentence and says a support analyst is looking into it;
- asks for each item listed under "Missing information" (skip this part if nothing is missing);
- lists 2-4 generic, safe first checks (e.g. sign out and in again, try another browser, note the exact error and time). Never suggest deleting data, changing system settings, or anything risky.
- Do not invent error explanations, links, phone numbers or ticket promises.

Respond with JSON only: {"reply": "..."}"""

_SOURCE_RE = re.compile(r"(KB-\d{3,})\s*§?\s*(steps|prerequisites|escalation)", re.IGNORECASE)
_TRAILING_CITE_RE = re.compile(r"\s*\[?\(?KB-\d{3,}\s*§?\s*\w*\]?\)?\.?\s*$", re.IGNORECASE)
_LEADING_NUM_RE = re.compile(r"^\s*(\d+[.)]|[-*•])\s*")


def _normalize_source(source: str, allowed_ids: set[str]) -> str | None:
    match = _SOURCE_RE.search(source or "")
    if not match or match.group(1).upper() not in allowed_ids:
        return None
    return f"{match.group(1).upper()} §{match.group(2).capitalize()}"


def _clean_step_text(text: str) -> str:
    text = _LEADING_NUM_RE.sub("", str(text or "").strip())
    return _TRAILING_CITE_RE.sub("", text).strip()


def _clean_contradiction(value) -> str | None:
    if not value or not isinstance(value, str):
        return None
    value = value.strip()
    return None if value.lower() in {"null", "none", "n/a", "no", ""} else value


def grounded_draft(ticket_text: str, top_articles: list[dict]) -> dict:
    """Write a reply grounded ONLY in the top-3 articles, citing a source per step.

    Returns {"status": "OK", "reply", "steps": [{"text", "source"}], "contradiction": str | None}
         or {"status": "NO_RELIABLE_MATCH"}.
    Steps whose source is not one of the provided articles/sections are dropped; if no
    valid step remains the result is NO_RELIABLE_MATCH (never send an uncited step).
    """
    articles = [
        {
            "id": a["id"],
            "title": a["title"],
            "prerequisites": a.get("prerequisites") or "",
            "steps": a.get("steps") or [],
            "escalation": a.get("escalation") or "",
        }
        for a in top_articles[:3]
    ]
    allowed_ids = {a["id"] for a in articles}
    user = f"Ticket: {ticket_text}\n\nArticles (JSON):\n{json.dumps(articles, ensure_ascii=False, indent=1)}"

    data = chat_json(GROUNDED_SYSTEM_PROMPT, user)
    if str(data.get("status", "")).upper() != "OK":
        return {"status": NO_RELIABLE_MATCH}

    steps = []
    for step in data.get("steps") or []:
        if not isinstance(step, dict):
            continue
        text = _clean_step_text(step.get("text"))
        source = _normalize_source(f"{step.get('source', '')}", allowed_ids)
        if text and source:
            steps.append({"text": text, "source": source})

    reply = str(data.get("reply") or "").strip()
    if not steps or not reply:
        return {"status": NO_RELIABLE_MATCH}
    return {
        "status": "OK",
        "reply": reply,
        "steps": steps,
        "contradiction": _clean_contradiction(data.get("contradiction")),
    }


def format_grounded_reply(draft: dict) -> str:
    """User-facing text: reply, then numbered steps each ending with [KB-xxx §Section]."""
    lines = [draft["reply"], ""]
    lines += [f"{i}. {s['text']} [{s['source']}]" for i, s in enumerate(draft["steps"], 1)]
    return "\n".join(lines)


def suggested_draft(ticket_text: str, classification: dict, missing_info: list[str]) -> str:
    """Analyst-editable reply for the no-match case, prefixed with WARNING_PREFIX."""
    missing = "\n".join(f"- {m}" for m in missing_info) or "- (nothing)"
    user = (
        f"Ticket: {ticket_text}\n"
        f"Category: {classification.get('category')} / {classification.get('subcategory')}\n"
        f"Missing information:\n{missing}"
    )
    data = chat_json(SUGGESTED_SYSTEM_PROMPT, user)
    reply = str(data.get("reply") or "").strip() or (
        "Thank you for reporting this. A support analyst is looking into your issue "
        "and will get back to you shortly."
    )
    return f"{WARNING_PREFIX}\n\n{reply}"
