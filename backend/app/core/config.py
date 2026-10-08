"""Application settings loaded from backend/.env (plan Section 2).

Import as `from app.core import config` and read `config.MATCH_THRESHOLD` etc.
Every value has a safe default so the app boots without a .env file.
"""
import os
from pathlib import Path

from dotenv import load_dotenv

BACKEND_DIR = Path(__file__).resolve().parents[2]
DATA_DIR = BACKEND_DIR / "data"

load_dotenv(BACKEND_DIR / ".env")

# --- LLM -------------------------------------------------------------------
GROQ_API_KEY: str = os.getenv("GROQ_API_KEY", "")
GROQ_MODEL: str = os.getenv("GROQ_MODEL", "openai/gpt-oss-120b")

# --- Database --------------------------------------------------------------
_raw_db = os.getenv("DATABASE_URL", "").strip()
# On Render, localhost has no database running; ignore localhost DATABASE_URL
if os.getenv("RENDER") and ("localhost" in _raw_db or "127.0.0.1" in _raw_db):
    print("[config] Running on Render with localhost DATABASE_URL. Falling back to SQLite.")
    DATABASE_URL: str = "sqlite:///./ticketdb.db"
elif not _raw_db:
    DATABASE_URL: str = "sqlite:///./ticketdb.db"
elif _raw_db.startswith("postgres://"):
    DATABASE_URL: str = _raw_db.replace("postgres://", "postgresql+psycopg2://", 1)
elif _raw_db.startswith("postgresql://") and not _raw_db.startswith("postgresql+"):
    DATABASE_URL: str = _raw_db.replace("postgresql://", "postgresql+psycopg2://", 1)
else:
    DATABASE_URL: str = _raw_db

# --- Pipeline tuning -------------------------------------------------------
MATCH_THRESHOLD: float = float(os.getenv("MATCH_THRESHOLD", "0.35"))
SPIKE_THRESHOLD: int = int(os.getenv("SPIKE_THRESHOLD", "6"))
SPIKE_WINDOW_MINUTES: int = int(os.getenv("SPIKE_WINDOW_MINUTES", "30"))

# --- Auth ------------------------------------------------------------------
JWT_SECRET: str = os.getenv(
    "JWT_SECRET", "dev-only-insecure-jwt-secret-change-me-0123456789"
)
JWT_ALGORITHM: str = os.getenv("JWT_ALGORITHM", "HS256")
JWT_EXPIRE_MINUTES: int = int(os.getenv("JWT_EXPIRE_MINUTES", "480"))

# --- Web -------------------------------------------------------------------
FRONTEND_ORIGIN: str = os.getenv("FRONTEND_ORIGIN", "http://localhost:5173")

# --- Domain constants (plan Section 4.2) -----------------------------------
APPS: list[str] = ["HR Portal", "PayFlow Payroll", "OrderHub", "InvenTrack", "ClaimDesk"]

ROLE_USER = "user"
ROLE_ANALYST = "analyst"
ROLE_ADMIN = "admin"

STATUS_RESOLVED_AUTO = "RESOLVED_AUTO"
STATUS_UNDER_EVALUATION = "UNDER_EVALUATION"
STATUS_AWAITING_USER = "AWAITING_USER"  # analyst asked the user a clarifying question
STATUS_RESOLVED_ANALYST = "RESOLVED_ANALYST"
RESOLVED_STATUSES = (STATUS_RESOLVED_AUTO, STATUS_RESOLVED_ANALYST)

ALERT_OPEN = "OPEN"
ALERT_TEAM_NOTIFIED = "TEAM_NOTIFIED"
