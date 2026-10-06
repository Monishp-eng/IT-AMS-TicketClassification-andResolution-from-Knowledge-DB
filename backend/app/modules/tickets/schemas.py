"""Ticket schemas (plan Section 7).

Two views of a ticket, chosen by the caller's role (tickets.service.to_view):

  UserTicketView  role "user". Plain resolution only: NO evidence, scores, top_score,
                  matched_terms, classification confidence/reason, contradiction, KB ids
                  or ai_draft. Built field by field, so nothing leaks by accident.
  TicketView      analyst / admin. Full view with evidence (heatmap), scores and §lineage.
                  Analyst-only extras (ai_draft, confidence…) live in
                  app.modules.analyst.schemas.AnalystTicketView.

`view` ("user" / "full") tags each response, so routes can declare TicketResponse.

TicketView uses from_attributes, so it validates straight from an ORM `Ticket`:
  - `steps`    is read from Ticket.draft_steps
  - `evidence` is read from Ticket.retrieval_results (ordered by rank)
"""
from datetime import datetime
from typing import Annotated, Literal

from pydantic import AliasChoices, BaseModel, ConfigDict, Field, field_validator

from app.core import config


class TicketCreate(BaseModel):
    description: str = Field(min_length=1)
    app: str | None = None
    error_text: str | None = None


class DraftStep(BaseModel):
    text: str
    source: str  # e.g. "KB-001 §Steps"


class EvidenceItem(BaseModel):
    """One of the top-3 retrieval results, with every score component (heatmap)."""

    model_config = ConfigDict(from_attributes=True)

    article_id: str
    title: str
    rank: int
    r_total: float
    s_tfidf: float
    s_keyword: float
    s_errorcode: float
    s_category: float
    s_app: float
    matched_terms: list[str] = []


class UserTicketView(BaseModel):
    """What the ticket owner sees (role "user")."""

    view: Literal["user"] = "user"
    id: str
    description: str
    app: str | None = None
    error_code: str | None = None
    status: str
    category: str | None = None
    subcategory: str | None = None
    team: str | None = None
    missing_info: list[str] = []
    resolution: str | None = None  # reply + numbered steps, citations removed; null until resolved
    kb_article_title: str | None = None  # "Based on knowledge article: …" (no id, no score)
    analyst_question: str | None = None
    asked_at: datetime | None = None
    user_reply: str | None = None
    replied_at: datetime | None = None
    created_at: datetime
    updated_at: datetime


class TicketView(BaseModel):
    """Full view for analyst / admin."""

    model_config = ConfigDict(from_attributes=True)

    view: Literal["full"] = "full"
    id: str
    description: str
    app: str | None = None
    error_code: str | None = None
    status: str
    category: str | None = None
    subcategory: str | None = None
    team: str | None = None
    missing_info: list[str] = []
    final_reply: str | None = None  # null until resolved
    steps: list[DraftStep] = Field(
        default_factory=list, validation_alias=AliasChoices("steps", "draft_steps")
    )
    evidence: list[EvidenceItem] = Field(
        default_factory=list, validation_alias=AliasChoices("evidence", "retrieval_results")
    )
    contradiction: str | None = None
    top_score: float = 0.0
    match_threshold: float = config.MATCH_THRESHOLD
    analyst_question: str | None = None
    asked_by_name: str | None = None
    asked_at: datetime | None = None
    user_reply: str | None = None
    replied_at: datetime | None = None
    created_at: datetime
    updated_at: datetime

    @field_validator("missing_info", "steps", "evidence", mode="before")
    @classmethod
    def _none_to_empty(cls, v):
        return v if v is not None else []


TicketResponse = Annotated[UserTicketView | TicketView, Field(discriminator="view")]


class FeedbackCreate(BaseModel):
    rating: Literal["up", "down"]


class ReplyCreate(BaseModel):
    """The user's answer to the analyst's clarifying question."""

    reply: str = Field(min_length=1, max_length=2000)


class OkResponse(BaseModel):
    ok: bool = True
