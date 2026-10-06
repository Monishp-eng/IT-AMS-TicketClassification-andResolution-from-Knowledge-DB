"""All SQLAlchemy tables (plan Section 5). Shared by every module.

Extra columns beyond Section 5 on `tickets`:
  - draft_steps:   JSON list of {"text", "source"} from the grounded draft
  - contradiction: text from the grounded draft's contradiction check
  - analyst_question, asked_by, asked_at, user_reply, replied_at:
      the single clarifying question an analyst may ask (status AWAITING_USER) and the user's answer
"""
from datetime import datetime, timezone

from sqlalchemy import JSON, Boolean, DateTime, Float, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.db import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    username: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    full_name: Mapped[str] = mapped_column(String(128))
    password_hash: Mapped[str] = mapped_column(String(128))
    role: Mapped[str] = mapped_column(String(16))  # user / analyst / admin
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class Article(Base):
    __tablename__ = "articles"

    id: Mapped[str] = mapped_column(String(16), primary_key=True)  # e.g. KB-001
    title: Mapped[str] = mapped_column(Text)
    category: Mapped[str] = mapped_column(String(64))
    subcategory: Mapped[str] = mapped_column(String(64))
    app: Mapped[str | None] = mapped_column(String(64), nullable=True)
    error_codes: Mapped[list] = mapped_column(JSON, default=list)
    keywords: Mapped[list] = mapped_column(JSON, default=list)
    symptoms: Mapped[str] = mapped_column(Text, default="")
    cause: Mapped[str] = mapped_column(Text, default="")
    prerequisites: Mapped[str] = mapped_column(Text, default="")
    steps: Mapped[list] = mapped_column(JSON, default=list)
    escalation: Mapped[str] = mapped_column(Text, default="")
    source: Mapped[str] = mapped_column(String(16), default="seed")  # seed / analyst
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class Ticket(Base):
    __tablename__ = "tickets"

    id: Mapped[str] = mapped_column(String(16), primary_key=True)  # T- + 4 digits
    created_by: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    approved_by: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)

    description: Mapped[str] = mapped_column(Text)
    app: Mapped[str | None] = mapped_column(String(64), nullable=True)
    error_code: Mapped[str | None] = mapped_column(String(32), nullable=True)
    normalized_text: Mapped[str] = mapped_column(Text, default="")

    category: Mapped[str | None] = mapped_column(String(64), nullable=True)
    subcategory: Mapped[str | None] = mapped_column(String(64), nullable=True)
    team: Mapped[str | None] = mapped_column(String(64), nullable=True)
    classification_confidence: Mapped[float] = mapped_column(Float, default=0.0)
    classification_reason: Mapped[str] = mapped_column(Text, default="")
    missing_info: Mapped[list] = mapped_column(JSON, default=list)

    status: Mapped[str] = mapped_column(String(32), index=True)
    top_score: Mapped[float] = mapped_column(Float, default=0.0)
    ai_draft: Mapped[str | None] = mapped_column(Text, nullable=True)
    draft_is_grounded: Mapped[bool] = mapped_column(Boolean, default=False)
    draft_steps: Mapped[list] = mapped_column(JSON, default=list)
    contradiction: Mapped[str | None] = mapped_column(Text, nullable=True)
    final_reply: Mapped[str | None] = mapped_column(Text, nullable=True)
    analyst_feedback: Mapped[str | None] = mapped_column(Text, nullable=True)
    sent_to_admin: Mapped[bool] = mapped_column(Boolean, default=False)
    alert_id: Mapped[int | None] = mapped_column(ForeignKey("alerts.id"), nullable=True)

    # One clarifying question per ticket (analyst → user) and the user's answer.
    analyst_question: Mapped[str | None] = mapped_column(Text, nullable=True)
    asked_by: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    asked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    user_reply: Mapped[str | None] = mapped_column(Text, nullable=True)
    replied_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, index=True)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow
    )

    creator: Mapped[User] = relationship(foreign_keys=[created_by])
    approver: Mapped[User | None] = relationship(foreign_keys=[approved_by])
    asker: Mapped[User | None] = relationship(foreign_keys=[asked_by])
    retrieval_results: Mapped[list["RetrievalResult"]] = relationship(
        back_populates="ticket",
        order_by="RetrievalResult.rank",
        cascade="all, delete-orphan",
    )

    @property
    def created_by_name(self) -> str | None:
        return self.creator.full_name if self.creator else None

    @property
    def asked_by_name(self) -> str | None:
        return self.asker.full_name if self.asker else None


class RetrievalResult(Base):
    __tablename__ = "retrieval_results"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    ticket_id: Mapped[str] = mapped_column(ForeignKey("tickets.id"), index=True)
    article_id: Mapped[str] = mapped_column(ForeignKey("articles.id"))
    rank: Mapped[int] = mapped_column(Integer)  # 1–3
    r_total: Mapped[float] = mapped_column(Float, default=0.0)
    s_tfidf: Mapped[float] = mapped_column(Float, default=0.0)
    s_keyword: Mapped[float] = mapped_column(Float, default=0.0)
    s_errorcode: Mapped[float] = mapped_column(Float, default=0.0)
    s_category: Mapped[float] = mapped_column(Float, default=0.0)
    s_app: Mapped[float] = mapped_column(Float, default=0.0)
    matched_terms: Mapped[list] = mapped_column(JSON, default=list)

    ticket: Mapped[Ticket] = relationship(back_populates="retrieval_results")
    article: Mapped[Article] = relationship()

    @property
    def title(self) -> str:
        """Article title, so EvidenceItem can be built straight from this row."""
        return self.article.title if self.article else self.article_id


class Feedback(Base):
    __tablename__ = "feedback"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    ticket_id: Mapped[str] = mapped_column(ForeignKey("tickets.id"), index=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    rating: Mapped[str] = mapped_column(String(8))  # up / down
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class Alert(Base):
    __tablename__ = "alerts"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    category: Mapped[str] = mapped_column(String(64))
    subcategory: Mapped[str] = mapped_column(String(64))
    team: Mapped[str] = mapped_column(String(64))
    ticket_count: Mapped[int] = mapped_column(Integer, default=0)
    ticket_ids: Mapped[list] = mapped_column(JSON, default=list)
    status: Mapped[str] = mapped_column(String(16), default="OPEN")  # OPEN / TEAM_NOTIFIED
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
