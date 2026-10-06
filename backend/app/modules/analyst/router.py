"""Analyst routes — mounted at /api/analyst (plan Section 7). Roles: analyst, admin."""
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.core.models import User
from app.core.security import require_role
from app.modules.analyst import service
from app.modules.analyst.schemas import (
    AnalystTicketView,
    ApproveRequest,
    AskRequest,
    RegenerateRequest,
)

router = APIRouter(tags=["analyst"])

analyst_or_admin = require_role("analyst", "admin")


@router.get("/queue", response_model=list[AnalystTicketView])
def get_queue(_: User = Depends(analyst_or_admin), db: Session = Depends(get_db)):
    return service.get_queue(db)


@router.post("/{ticket_id}/approve", response_model=AnalystTicketView)
def approve_ticket(
    ticket_id: str,
    payload: ApproveRequest,
    analyst: User = Depends(analyst_or_admin),
    db: Session = Depends(get_db),
):
    return service.approve(db, ticket_id, payload, analyst)


@router.post("/{ticket_id}/ask", response_model=AnalystTicketView)
def ask_user(
    ticket_id: str,
    payload: AskRequest,
    analyst: User = Depends(analyst_or_admin),
    db: Session = Depends(get_db),
):
    return service.ask(db, ticket_id, payload, analyst)


@router.post("/{ticket_id}/regenerate", response_model=AnalystTicketView)
def regenerate_draft(
    ticket_id: str,
    payload: RegenerateRequest,
    analyst: User = Depends(analyst_or_admin),
    db: Session = Depends(get_db),
):
    return service.regenerate(db, ticket_id, payload, analyst)
