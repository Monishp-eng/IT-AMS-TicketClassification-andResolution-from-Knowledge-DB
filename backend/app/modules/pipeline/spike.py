"""Spike detection (plan Section 6.8)."""
from datetime import datetime, timedelta, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core import config
from app.core.models import Alert, Ticket


def check_spike(db: Session, ticket: Ticket) -> Alert | None:
    """Raise/extend an admin alert when many same-type tickets arrive quickly.

    - An OPEN alert for this category+subcategory created within the window → append
      the ticket to it.
    - Otherwise, if the window holds >= SPIKE_THRESHOLD such tickets → create an OPEN
      alert listing all of them and link them to it.
    The ticket must already be flushed. Caller commits. Returns the alert or None.
    """
    if not ticket.category or not ticket.subcategory:
        return None

    # All timestamps are written in UTC (models.utcnow); SQLite stores them naive,
    # so compare against a naive UTC cutoff there.
    cutoff = datetime.now(timezone.utc) - timedelta(minutes=config.SPIKE_WINDOW_MINUTES)
    if db.get_bind().dialect.name == "sqlite":
        cutoff = cutoff.replace(tzinfo=None)

    same_type = (Ticket.category == ticket.category) & (Ticket.subcategory == ticket.subcategory)

    alert = db.scalar(
        select(Alert)
        .where(
            Alert.category == ticket.category,
            Alert.subcategory == ticket.subcategory,
            Alert.status == config.ALERT_OPEN,
            Alert.created_at >= cutoff,
        )
        .order_by(Alert.created_at.desc())
    )
    if alert is not None:
        if ticket.id not in alert.ticket_ids:
            alert.ticket_ids = [*alert.ticket_ids, ticket.id]  # reassign so JSON change is tracked
            alert.ticket_count = len(alert.ticket_ids)
        ticket.alert_id = alert.id
        return alert

    recent = db.scalars(
        select(Ticket).where(same_type, Ticket.created_at >= cutoff).order_by(Ticket.created_at)
    ).all()
    if len(recent) < config.SPIKE_THRESHOLD:
        return None

    alert = Alert(
        category=ticket.category,
        subcategory=ticket.subcategory,
        team=ticket.team or "",
        ticket_ids=[t.id for t in recent],
        ticket_count=len(recent),
        status=config.ALERT_OPEN,
    )
    db.add(alert)
    db.flush()
    for t in recent:
        t.alert_id = alert.id
    return alert
