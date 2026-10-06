"""Ticket routes — mounted at /api/tickets (plan Section 7). No business logic here.

Every ticket response goes through service.to_view(): role "user" gets UserTicketView
(no scores/evidence/drafts), analyst/admin get the full TicketView.
"""
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.core.models import User
from app.core.security import get_current_user, require_role
from app.modules.tickets import service
from app.modules.tickets.schemas import (
    FeedbackCreate,
    OkResponse,
    ReplyCreate,
    TicketCreate,
    TicketResponse,
)

router = APIRouter(tags=["tickets"])


@router.post("", response_model=TicketResponse)
def create_ticket(
    payload: TicketCreate,
    user: User = Depends(require_role("user", "analyst", "admin")),
    db: Session = Depends(get_db),
):
    return service.to_view(db, user, service.create_ticket(db, user, payload))


@router.get("", response_model=list[TicketResponse])
def list_tickets(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return [service.to_view(db, user, t) for t in service.list_tickets(db, user)]


@router.get("/{ticket_id}", response_model=TicketResponse)
def get_ticket(
    ticket_id: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)
):
    return service.to_view(db, user, service.get_ticket(db, user, ticket_id))


@router.post("/{ticket_id}/feedback", response_model=OkResponse)
def give_feedback(
    ticket_id: str,
    payload: FeedbackCreate,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    service.give_feedback(db, user, ticket_id, payload)
    return OkResponse()


@router.post("/{ticket_id}/reply", response_model=TicketResponse)
def reply_to_question(
    ticket_id: str,
    payload: ReplyCreate,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return service.to_view(db, user, service.reply_to_question(db, user, ticket_id, payload))
