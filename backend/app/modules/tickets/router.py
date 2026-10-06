"""Ticket routes — mounted at /api/tickets (plan Section 7). No business logic here."""
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.core.models import User
from app.core.security import get_current_user, require_role
from app.modules.tickets import service
from app.modules.tickets.schemas import FeedbackCreate, OkResponse, TicketCreate, TicketView

router = APIRouter(tags=["tickets"])


@router.post("", response_model=TicketView)
def create_ticket(
    payload: TicketCreate,
    user: User = Depends(require_role("user", "analyst", "admin")),
    db: Session = Depends(get_db),
):
    return service.create_ticket(db, user, payload)


@router.get("", response_model=list[TicketView])
def list_tickets(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return service.list_tickets(db, user)


@router.get("/{ticket_id}", response_model=TicketView)
def get_ticket(
    ticket_id: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)
):
    return service.get_ticket(db, user, ticket_id)


@router.post("/{ticket_id}/feedback", response_model=OkResponse)
def give_feedback(
    ticket_id: str,
    payload: FeedbackCreate,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    service.give_feedback(db, user, ticket_id, payload)
    return OkResponse()
