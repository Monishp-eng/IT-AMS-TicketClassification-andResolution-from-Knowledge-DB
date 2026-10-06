"""Admin business logic (plan Section 7)."""
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core import config
from app.core.exceptions import BadRequestError, NotFoundError
from app.core.models import Alert, Article, Ticket
from app.modules.admin.schemas import ArticleCreate, EscalationView
from app.modules.pipeline import service as pipeline_service


def list_escalations(db: Session) -> list[EscalationView]:
    """Analyst-approved tickets copied to admin, newest first (GET /api/admin/escalations)."""
    tickets = db.scalars(
        select(Ticket)
        .where(Ticket.sent_to_admin.is_(True))
        .order_by(Ticket.updated_at.desc(), Ticket.id.desc())
    ).all()
    return [
        EscalationView.model_validate(t).model_copy(update={
            "approved_by_username": t.approver.username if t.approver else None,
            "approved_by_name": t.approver.full_name if t.approver else None,
        })
        for t in tickets
    ]


def list_alerts(db: Session) -> list[Alert]:
    """Spike alerts newest first (GET /api/admin/alerts)."""
    return list(db.scalars(select(Alert).order_by(Alert.created_at.desc(), Alert.id.desc())).all())


def notify_team(db: Session, alert_id: int) -> Alert:
    """Mark the owning team as notified (POST /api/admin/alerts/{id}/notify)."""
    alert = db.get(Alert, alert_id)
    if alert is None:
        raise NotFoundError(f"Alert {alert_id} not found")
    if alert.status == config.ALERT_TEAM_NOTIFIED:
        raise BadRequestError(f"{alert.team} was already notified for alert {alert_id}")
    alert.status = config.ALERT_TEAM_NOTIFIED
    db.commit()
    db.refresh(alert)
    return alert


def list_articles(db: Session) -> list[Article]:
    """All KB articles, by id (GET /api/admin/articles). `source` drives the UI badge."""
    return list(db.scalars(select(Article).order_by(Article.id)).all())


def add_article(db: Session, payload: ArticleCreate) -> Article:
    """Add a KB article and rebuild the index (POST /api/admin/articles)."""
    if pipeline_service.team_for(payload.category, payload.subcategory) is None:
        raise BadRequestError(f"Unknown category/subcategory: {payload.category} / {payload.subcategory}")

    data = payload.model_dump()
    data["keywords"] = [k.strip().lower() for k in data["keywords"] if k.strip()]
    data["error_codes"] = [c.strip().upper() for c in data["error_codes"] if c.strip()]
    data["steps"] = [s.strip() for s in data["steps"] if s.strip()]
    if not data["steps"]:
        raise BadRequestError("An article needs at least one non-empty step")

    article = Article(**data, id=pipeline_service.next_article_id(db), source="admin")
    db.add(article)
    db.commit()
    pipeline_service.rebuild_index(db)
    db.refresh(article)
    return article
