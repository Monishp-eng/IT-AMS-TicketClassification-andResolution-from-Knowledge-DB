"""Ticket normalization (plan Section 6.1)."""
import re

from app.core import config

ERROR_CODE_RE = re.compile(r"\b[A-Z]{2,6}-\d{3,5}\b", re.IGNORECASE)

# Lowercase name → canonical app. Full names from config.APPS, plus the short
# name users commonly type for multi-word apps.
APP_ALIASES: dict[str, str] = {app.lower(): app for app in config.APPS}
APP_ALIASES["payflow"] = "PayFlow Payroll"

_NOT_SURE = {"", "not sure", "none", "unknown"}


def clean_text(text: str) -> str:
    """Lowercase, keep only [a-z0-9-] and spaces, collapse whitespace."""
    text = re.sub(r"[^a-z0-9\-\s]", " ", (text or "").lower())
    return re.sub(r"\s+", " ", text).strip()


def extract_error_code(*sources: str | None) -> str | None:
    """First error code found, checking sources in order. Returned uppercase."""
    for source in sources:
        if source:
            match = ERROR_CODE_RE.search(source)
            if match:
                return match.group(0).upper()
    return None


def detect_app(description: str) -> str | None:
    lowered = (description or "").lower()
    # Longest alias first so "payflow payroll" wins over "payflow".
    for alias in sorted(APP_ALIASES, key=len, reverse=True):
        if re.search(rf"\b{re.escape(alias)}\b", lowered):
            return APP_ALIASES[alias]
    return None


def normalize(description: str, app: str | None, error_text: str | None) -> dict:
    """Clean the ticket text and extract error code + application.

    Returns {"text", "error_code", "app"}.
    """
    provided = (app or "").strip()
    if provided.lower() in _NOT_SURE:
        provided = ""
    return {
        "text": clean_text(description),
        "error_code": extract_error_code(error_text, description),
        "app": APP_ALIASES.get(provided.lower(), provided) or detect_app(description),
    }
