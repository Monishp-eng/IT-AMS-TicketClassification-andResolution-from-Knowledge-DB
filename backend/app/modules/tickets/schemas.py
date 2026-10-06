"""Ticket schemas (plan Section 7).

TicketView is the USER-FACING view and must NEVER include `ai_draft`
(an unverified draft must not reach the user — Section 7 / Definition of Done).
Analyst-only fields live in app.modules.analyst.schemas.AnalystTicketView.

All views use from_attributes, so routers can return ORM `Ticket` objects directly:
  - `steps`    is read from Ticket.draft_steps
  - `evidence` is read from Ticket.retrieval_results (ordered by rank)
"""
from datetime import datetime
from typing import Literal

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


class TicketView(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    description: str
    app: str | None = None
    error_code: str | None = None
    status: str
    category: str | None = None
    subcategory: str | None = None
    team: str | None = None
    missing_info: list[str] = []
    final_reply: str | None = None  # null while UNDER_EVALUATION
    steps: list[DraftStep] = Field(
        default_factory=list, validation_alias=AliasChoices("steps", "draft_steps")
    )
    evidence: list[EvidenceItem] = Field(
        default_factory=list, validation_alias=AliasChoices("evidence", "retrieval_results")
    )
    contradiction: str | None = None
    top_score: float = 0.0
    match_threshold: float = config.MATCH_THRESHOLD
    created_at: datetime

    @field_validator("missing_info", "steps", "evidence", mode="before")
    @classmethod
    def _none_to_empty(cls, v):
        return v if v is not None else []


class FeedbackCreate(BaseModel):
    rating: Literal["up", "down"]


class OkResponse(BaseModel):
    ok: bool = True
