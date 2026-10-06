"""Missing-information detective — rule based (plan Section 6.4)."""
import re

# Word boundaries matter: "am" must not match inside "team"; "9am" / "10:30" still count.
TIME_RE = re.compile(
    r"\b(today|yesterday|since|morning|am|pm|hours?|minutes?)\b"
    r"|\b\d{1,2}\s?(am|pm)\b"
    r"|\b\d{1,2}:\d{2}\b",
    re.IGNORECASE,
)
IMPACT_RE = re.compile(
    r"\b(users|everyone|team|all|only me|blocked|cannot work|can'?t work)\b", re.IGNORECASE
)
MIN_WORDS = 8


def detect_missing(norm: dict, description: str) -> list[str]:
    """Return a human-readable list of what the ticket is missing."""
    missing = []
    if not norm.get("error_code"):
        missing.append("Error code / error message")
    if not norm.get("app"):
        missing.append("Application name")
    if not TIME_RE.search(description or ""):
        missing.append("When the issue started")
    if not IMPACT_RE.search(description or ""):
        missing.append("Number of users affected / business impact")
    if len((description or "").split()) < MIN_WORDS:
        missing.append("More detailed description")
    return missing
