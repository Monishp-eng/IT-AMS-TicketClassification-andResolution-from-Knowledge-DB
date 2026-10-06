"""Ticket business logic (plan Sections 5A, 7)."""
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core import config
from app.core.exceptions import BadRequestError, NotFoundError
from app.core.models import Article, Feedback, Ticket, User, utcnow
from app.modules.pipeline import service as pipeline_service
from app.modules.tickets.schemas import (
    FeedbackCreate,
    ReplyCreate,
    TicketCreate,
    TicketView,
    UserTicketView,
)


def _kb_article_title(db: Session, ticket: Ticket) -> str | None:
    """Title of the article the resolution cites most (None if it cites none)."""
    cited = pipeline_service.cited_article_ids(ticket.final_reply)
    if not cited:
        return None
    for r in ticket.retrieval_results:
        if r.article_id == cited[0]:
            return r.title
    article = db.get(Article, cited[0])
    return article.title if article else None


def user_view(db: Session, ticket: Ticket) -> UserTicketView:
    """The owner's view: plain resolution, no scores/evidence/KB ids/drafts (built explicitly)."""
    resolved = ticket.status in config.RESOLVED_STATUSES
    return UserTicketView(
        id=ticket.id,
        description=ticket.description,
        app=ticket.app,
        error_code=ticket.error_code,
        status=ticket.status,
        category=ticket.category,
        subcategory=ticket.subcategory,
        team=ticket.team,
        missing_info=ticket.missing_info or [],
        resolution=pipeline_service.strip_citations(ticket.final_reply) if resolved else None,
        kb_article_title=_kb_article_title(db, ticket) if resolved else None,
        analyst_question=ticket.analyst_question,
        asked_at=ticket.asked_at,
        user_reply=ticket.user_reply,
        replied_at=ticket.replied_at,
        created_at=ticket.created_at,
        updated_at=ticket.updated_at,
    )


def to_view(db: Session, user: User, ticket: Ticket) -> UserTicketView | TicketView:
    """Role "user" gets UserTicketView; analyst/admin get the full TicketView."""
    if user.role == config.ROLE_USER:
        return user_view(db, ticket)
    return TicketView.model_validate(ticket)


def create_ticket(db: Session, user: User, payload: TicketCreate) -> Ticket:
    """Raise a ticket and run it through the pipeline (POST /api/tickets).

    created_by comes from the token user, never from the body.
    """
    return pipeline_service.process_ticket(db, payload, user)


def list_tickets(db: Session, user: User) -> list[Ticket]:
    """Newest first. Role "user" sees only their own tickets; analyst/admin see all."""
    query = select(Ticket).order_by(Ticket.created_at.desc(), Ticket.id.desc())
    if user.role == config.ROLE_USER:
        query = query.where(Ticket.created_by == user.id)
    return list(db.scalars(query).all())


def get_ticket(db: Session, user: User, ticket_id: str) -> Ticket:
    """Owner, analyst or admin. Another user's ticket → 404 (not 403, so ids don't leak)."""
    ticket = db.get(Ticket, ticket_id)
    if ticket is None or (user.role == config.ROLE_USER and ticket.created_by != user.id):
        raise NotFoundError(f"Ticket {ticket_id} not found")
    return ticket


def _own_ticket(db: Session, user: User, ticket_id: str) -> Ticket:
    ticket = db.get(Ticket, ticket_id)
    if ticket is None or ticket.created_by != user.id:
        raise NotFoundError(f"Ticket {ticket_id} not found")
    return ticket


def give_feedback(db: Session, user: User, ticket_id: str, payload: FeedbackCreate) -> None:
    """Record "Was this helpful?" on a resolved ticket. Owner only; a second vote replaces the first."""
    ticket = _own_ticket(db, user, ticket_id)
    if ticket.status not in config.RESOLVED_STATUSES:
        raise BadRequestError("Feedback is only possible once the ticket is resolved")

    feedback = db.scalar(
        select(Feedback).where(Feedback.ticket_id == ticket_id, Feedback.user_id == user.id)
    )
    if feedback is None:
        db.add(Feedback(ticket_id=ticket_id, user_id=user.id, rating=payload.rating))
    else:
        feedback.rating = payload.rating
    db.commit()


def reply_to_question(db: Session, user: User, ticket_id: str, payload: ReplyCreate) -> Ticket:
    """Answer the analyst's clarifying question (POST /api/tickets/{id}/reply). Owner only.

    Re-runs the pipeline on description + answer and returns the ticket to UNDER_EVALUATION
    with a fresh draft for the analyst (never auto-sent). If Groq fails nothing is saved.
    """
    ticket = _own_ticket(db, user, ticket_id)
    if ticket.status != config.STATUS_AWAITING_USER:
        raise BadRequestError(f"Ticket {ticket_id} is not waiting for your reply")
    reply = payload.reply.strip()
    if not reply:
        raise BadRequestError("Reply is empty")

    ticket.user_reply = reply
    ticket.replied_at = utcnow()
    try:
        return pipeline_service.reanalyze_ticket(db, ticket)
    except Exception:
        db.rollback()  # keep the ticket AWAITING_USER so the user can try again
        raise
