"""Analyst business logic (plan Section 7, no-match flow in Section 1 step 6)."""
import re

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core import config
from app.core.exceptions import BadRequestError, NotFoundError
from app.core.models import Article, Ticket, User, utcnow
from app.modules.analyst.schemas import ApproveRequest, AskRequest, RegenerateRequest
from app.modules.pipeline import service as pipeline_service

_LIST_MARKER_RE = re.compile(r"^\s*(\d+[.)]|[-*•])\s*")
_MAX_TITLE = 120


def _queue_key(t: Ticket) -> tuple:
    """User replied (newest reply first) → waiting for analyst (oldest first) → waiting for user."""
    if t.status == config.STATUS_UNDER_EVALUATION and t.user_reply:
        return (0, -t.replied_at.timestamp(), t.id)
    if t.status == config.STATUS_UNDER_EVALUATION:
        return (1, t.created_at.timestamp(), t.id)
    return (2, (t.asked_at or t.created_at).timestamp(), t.id)


def get_queue(db: Session) -> list[Ticket]:
    """UNDER_EVALUATION + AWAITING_USER tickets (GET /api/analyst/queue), see _queue_key."""
    tickets = db.scalars(
        select(Ticket).where(
            Ticket.status.in_([config.STATUS_UNDER_EVALUATION, config.STATUS_AWAITING_USER])
        )
    ).all()
    return sorted(tickets, key=_queue_key)


def _ticket_under_evaluation(db: Session, ticket_id: str) -> Ticket:
    ticket = db.get(Ticket, ticket_id)
    if ticket is None:
        raise NotFoundError(f"Ticket {ticket_id} not found")
    if ticket.status != config.STATUS_UNDER_EVALUATION:
        raise BadRequestError(f"Ticket {ticket_id} is {ticket.status}, not UNDER_EVALUATION")
    return ticket


def _checked_pair(ticket: Ticket, category: str | None, subcategory: str | None) -> tuple[str, str, str]:
    """(category, subcategory, team) with the ticket's values as defaults; unknown pair → 400."""
    category = category or ticket.category
    subcategory = subcategory or ticket.subcategory
    team = pipeline_service.team_for(category, subcategory)
    if team is None:
        raise BadRequestError(f"Unknown category/subcategory: {category} / {subcategory}")
    return category, subcategory, team


def ask(db: Session, ticket_id: str, body: AskRequest, user: User) -> Ticket:
    """Send the ticket owner ONE clarifying question (POST /api/analyst/{id}/ask) → AWAITING_USER."""
    ticket = _ticket_under_evaluation(db, ticket_id)
    if ticket.analyst_question:
        raise BadRequestError(f"A question was already asked on {ticket_id} (only one per ticket)")
    question = body.question.strip()
    if not question:
        raise BadRequestError("Question is empty")

    ticket.analyst_question = question
    ticket.asked_by = user.id
    ticket.asked_at = utcnow()
    ticket.status = config.STATUS_AWAITING_USER
    db.commit()
    db.refresh(ticket)
    return ticket


def regenerate(db: Session, ticket_id: str, body: RegenerateRequest, user: User) -> Ticket:
    """Re-draft with the analyst's category/subcategory (POST /api/analyst/{id}/regenerate).

    Re-runs retrieval + draft (not classification) on the description and any user reply.
    A grounded result is stored as a draft for the analyst; nothing is sent.
    """
    ticket = _ticket_under_evaluation(db, ticket_id)
    category, subcategory, team = _checked_pair(ticket, body.category, body.subcategory)
    changed = (category, subcategory) != (ticket.category, ticket.subcategory)
    classification = {
        "category": category,
        "subcategory": subcategory,
        "team": team,
        "confidence": 1.0 if changed else ticket.classification_confidence,
        "reason": f"Set by {user.full_name}." if changed else ticket.classification_reason,
    }
    return pipeline_service.reanalyze_ticket(db, ticket, classification=classification)


def approve(db: Session, ticket_id: str, body: ApproveRequest, user: User) -> Ticket:
    """Approve & send the analyst's reply (POST /api/analyst/{id}/approve).

    approved_by comes from the token user. Optionally saves the reply as a KB article
    and rebuilds the retrieval index (learning loop).
    """
    ticket = _ticket_under_evaluation(db, ticket_id)

    final_reply = pipeline_service.strip_warning_prefix(body.final_reply)
    if not final_reply:
        raise BadRequestError("final_reply is empty")

    if body.category or body.subcategory:
        ticket.category, ticket.subcategory, ticket.team = _checked_pair(
            ticket, body.category, body.subcategory
        )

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
    steps = _reply_steps(pipeline_service.strip_citations(reply))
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
