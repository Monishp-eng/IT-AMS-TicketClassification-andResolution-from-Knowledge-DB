"""Seed demo users + KB articles on startup, only into empty tables (plan Sections 5, 5A).

The labeled tickets in data/tickets.json are NOT inserted — they are only used by /api/evaluate.
"""
import json

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core import config
from app.core.models import Article, User
from app.core.security import hash_password

# Fictional demo credentials for the prototype only.
DEMO_USERS = [
    {"username": "user1", "password": "user123", "full_name": "Demo User One", "role": "user"},
    {"username": "tester1", "password": "tester123", "full_name": "Demo Tester One", "role": "user"},
    {"username": "analyst1", "password": "analyst123", "full_name": "Demo Analyst One", "role": "analyst"},
    {"username": "admin1", "password": "admin123", "full_name": "Demo Admin One", "role": "admin"},
]


def _is_empty(db: Session, model) -> bool:
    return db.scalar(select(func.count()).select_from(model)) == 0


def seed_users(db: Session) -> int:
    if not _is_empty(db, User):
        return 0
    for u in DEMO_USERS:
        db.add(
            User(
                username=u["username"],
                full_name=u["full_name"],
                role=u["role"],
                password_hash=hash_password(u["password"]),
            )
        )
    db.commit()
    return len(DEMO_USERS)


def seed_articles(db: Session) -> int:
    if not _is_empty(db, Article):
        return 0
    with open(config.DATA_DIR / "articles.json", encoding="utf-8") as f:
        articles = json.load(f)
    for a in articles:
        db.add(Article(**a, source="seed"))
    db.commit()
    return len(articles)


def seed(db: Session) -> None:
    users = seed_users(db)
    articles = seed_articles(db)
    if users or articles:
        print(f"[seed] inserted {users} users, {articles} articles")
