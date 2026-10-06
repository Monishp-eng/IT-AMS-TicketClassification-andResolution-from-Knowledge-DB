"""Ticket business logic (plan Sections 5A, 7)."""
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core import config
from app.core.exceptions import BadRequestError, NotFoundError
from app.core.models import Feedback, Ticket, User
from app.modules.pipeline import service as pipeline_service
from app.modules.tickets.schemas import FeedbackCreate, TicketCreate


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


def give_feedback(db: Session, user: User, ticket_id: str, payload: FeedbackCreate) -> None:
    """Record 👍/👎 on a resolved ticket. Owner only; a second vote replaces the first."""
    ticket = db.get(Ticket, ticket_id)
    if ticket is None or ticket.created_by != user.id:
        raise NotFoundError(f"Ticket {ticket_id} not found")
    if ticket.status == config.STATUS_UNDER_EVALUATION:
        raise BadRequestError("Feedback is only possible once the ticket is resolved")

    feedback = db.scalar(
        select(Feedback).where(Feedback.ticket_id == ticket_id, Feedback.user_id == user.id)
    )
    if feedback is None:
        db.add(Feedback(ticket_id=ticket_id, user_id=user.id, rating=payload.rating))
    else:
        feedback.rating = payload.rating
    db.commit()
