"""Admin routes — mounted at /api/admin (plan Section 7). Role: admin."""
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.core.security import require_role
from app.modules.admin import service
from app.modules.admin.schemas import AlertView, ArticleCreate, ArticleView, EscalationView

router = APIRouter(tags=["admin"], dependencies=[Depends(require_role("admin"))])


@router.get("/escalations", response_model=list[EscalationView])
def list_escalations(db: Session = Depends(get_db)):
    return service.list_escalations(db)


@router.get("/alerts", response_model=list[AlertView])
def list_alerts(db: Session = Depends(get_db)):
    return service.list_alerts(db)


@router.post("/alerts/{alert_id}/notify", response_model=AlertView)
def notify_alert(alert_id: int, db: Session = Depends(get_db)):
    return service.notify_team(db, alert_id)


@router.get("/articles", response_model=list[ArticleView])
def list_articles(db: Session = Depends(get_db)):
    return service.list_articles(db)


@router.post("/articles", response_model=ArticleView)
def create_article(payload: ArticleCreate, db: Session = Depends(get_db)):
    return service.add_article(db, payload)
