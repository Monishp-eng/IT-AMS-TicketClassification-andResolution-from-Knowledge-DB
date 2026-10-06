"""Analyst business logic (plan Section 7, no-match flow in Section 1 step 6)."""
import re

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core import config
from app.core.exceptions import BadRequestError, NotFoundError
from app.core.models import Article, Ticket, User
from app.modules.analyst.schemas import ApproveRequest
from app.modules.pipeline import service as pipeline_service

_LIST_MARKER_RE = re.compile(r"^\s*(\d+[.)]|[-*•])\s*")
_MAX_TITLE = 120


def get_queue(db: Session) -> list[Ticket]:
    """UNDER_EVALUATION tickets, oldest first (GET /api/analyst/queue)."""
    return list(
        db.scalars(
            select(Ticket)
            .where(Ticket.status == config.STATUS_UNDER_EVALUATION)
            .order_by(Ticket.created_at, Ticket.id)
        ).all()
    )


def approve(db: Session, ticket_id: str, body: ApproveRequest, user: User) -> Ticket:
    """Approve & send the analyst's reply (POST /api/analyst/{id}/approve).

    approved_by comes from the token user. Optionally saves the reply as a KB article
    and rebuilds the retrieval index (learning loop).
    """
    ticket = db.get(Ticket, ticket_id)
    if ticket is None:
        raise NotFoundError(f"Ticket {ticket_id} not found")
    if ticket.status != config.STATUS_UNDER_EVALUATION:
        raise BadRequestError(f"Ticket {ticket_id} is {ticket.status}, not UNDER_EVALUATION")

    final_reply = pipeline_service.strip_warning_prefix(body.final_reply)
    if not final_reply:
        raise BadRequestError("final_reply is empty")

    if body.category or body.subcategory:
        category = body.category or ticket.category
        subcategory = body.subcategory or ticket.subcategory
        team = pipeline_service.team_for(category, subcategory)
        if team is None:
            raise BadRequestError(f"Unknown category/subcategory: {category} / {subcategory}")
        ticket.category, ticket.subcategory, ticket.team = category, subcategory, team

    ticket.status = config.STATUS_RESOLVED_ANALYST
    ticket.final_reply = final_reply
    ticket.analyst_feedback = body.analyst_feedback
    ticket.approved_by = user.id
    ticket.sent_to_admin = True

    if body.save_as_kb:
        db.add(_article_from_reply(db, ticket, final_reply, body.kb_title))

    db.commit()
    if body.save_as_kb:
        pipeline_service.rebuild_index(db)
    db.refresh(ticket)
    return ticket


def _reply_steps(reply: str) -> list[str]:
    """Non-empty reply lines, without list numbering/bullets."""
    lines = (_LIST_MARKER_RE.sub("", line).strip() for line in reply.splitlines())
    return [line for line in lines if line]


def _article_from_reply(db: Session, ticket: Ticket, reply: str, kb_title: str | None) -> Article:
    steps = _reply_steps(reply)
    title = (kb_title or "").strip() or steps[0]
    return Article(
        id=pipeline_service.next_article_id(db),
        title=title[:_MAX_TITLE],
        category=ticket.category,
        subcategory=ticket.subcategory,
        app=ticket.app,
        error_codes=[ticket.error_code] if ticket.error_code else [],
        keywords=pipeline_service.extract_keywords(f"{ticket.description}\n{reply}", top_n=6),
        symptoms=ticket.description,
        cause="",
        prerequisites="",
        steps=steps,
        escalation=f"Escalate to {ticket.team} if the issue persists after these steps.",
        source="analyst",
    )
