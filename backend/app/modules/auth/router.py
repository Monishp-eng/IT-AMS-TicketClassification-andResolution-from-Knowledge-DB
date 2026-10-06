"""Auth routes — mounted at /api/auth (plan Section 7)."""
from fastapi import APIRouter, Depends
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.core.models import User
from app.core.security import get_current_user
from app.modules.auth import service
from app.modules.auth.schemas import TokenResponse, UserOut

router = APIRouter(tags=["auth"])


@router.post("/login", response_model=TokenResponse)
def login(form: OAuth2PasswordRequestForm = Depends(), db: Session = Depends(get_db)):
    return service.login(db, form.username, form.password)


@router.get("/me", response_model=UserOut)
def me(user: User = Depends(get_current_user)):
    return user
