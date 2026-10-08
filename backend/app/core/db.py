"""Database engine, session factory and declarative Base (SQLAlchemy 2.0).

Works with PostgreSQL and SQLite — only DATABASE_URL changes.
"""
from collections.abc import Iterator

from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.core import config

def _create_engine_with_fallback(url: str):
    is_sqlite = url.startswith("sqlite")
    eng = create_engine(
        url,
        # SQLite connections are used across FastAPI's threadpool workers.
        connect_args={"check_same_thread": False} if is_sqlite else {},
        pool_pre_ping=not is_sqlite,
    )
    if not is_sqlite:
        try:
            with eng.connect() as conn:
                pass
        except Exception as exc:
            print(f"[db warning] PostgreSQL connection failed: {exc}")
            print("[db fallback] Falling back to SQLite database ./ticketdb.db")
            return _create_engine_with_fallback("sqlite:///./ticketdb.db")
    return eng


engine = _create_engine_with_fallback(config.DATABASE_URL)
SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


class Base(DeclarativeBase):
    pass


def get_db() -> Iterator[Session]:
    """FastAPI dependency: one session per request, always closed."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
