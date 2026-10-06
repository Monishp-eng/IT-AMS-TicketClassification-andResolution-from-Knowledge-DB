"""Single shared Groq client + safe JSON helper (plan Section 6.2).

Every LLM call goes through chat_json(): temperature 0, JSON mode, one retry,
and a GroqError (→ HTTP 502) instead of a crash.
"""
import json

from groq import Groq

from app.core import config
from app.core.exceptions import GroqError

_client: Groq | None = None


def get_client() -> Groq:
    """Create the client lazily so the app still boots without GROQ_API_KEY."""
    global _client
    if _client is None:
        if not config.GROQ_API_KEY or config.GROQ_API_KEY == "your_key_here":
            raise GroqError("GROQ_API_KEY is not set in backend/.env")
        _client = Groq(api_key=config.GROQ_API_KEY)
    return _client


def chat_json(system: str, user: str) -> dict:
    """Call Groq in JSON mode and return the parsed object. Retries once, then raises GroqError."""
    client = get_client()
    last_error: Exception | None = None
    for _ in range(2):
        try:
            response = client.chat.completions.create(
                model=config.GROQ_MODEL,
                temperature=0,
                response_format={"type": "json_object"},
                messages=[
                    {"role": "system", "content": system},
                    {"role": "user", "content": user},
                ],
            )
            data = json.loads(response.choices[0].message.content or "")
            if not isinstance(data, dict):
                raise ValueError("Groq returned JSON that is not an object")
            return data
        except Exception as exc:  # API error, timeout, invalid JSON
            last_error = exc
    raise GroqError(f"Groq call failed after retry: {last_error}")
