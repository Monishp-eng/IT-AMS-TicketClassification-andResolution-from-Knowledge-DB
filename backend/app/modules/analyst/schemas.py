"""Analyst schemas (plan Section 7). AnalystTicketView MAY include ai_draft."""
from pydantic import BaseModel, Field

from app.modules.tickets.schemas import TicketView


class AnalystTicketView(TicketView):
    ai_draft: str | None = None  # starts with the warning prefix when not grounded
    draft_is_grounded: bool = False
    classification_confidence: float = 0.0
    classification_reason: str = ""
    analyst_feedback: str | None = None
    created_by: int
    created_by_name: str | None = None
    approved_by: int | None = None


class ApproveRequest(BaseModel):
    final_reply: str = Field(min_length=1)
    analyst_feedback: str = ""
    category: str | None = None
    subcategory: str | None = None
    save_as_kb: bool = False
    kb_title: str | None = None


class AskRequest(BaseModel):
    """The single clarifying question an analyst may send to the ticket owner."""

    question: str = Field(min_length=1, max_length=1000)


class RegenerateRequest(BaseModel):
    """Re-draft with these (possibly analyst-edited) values; omitted = keep the ticket's."""

    category: str | None = None
    subcategory: str | None = None
