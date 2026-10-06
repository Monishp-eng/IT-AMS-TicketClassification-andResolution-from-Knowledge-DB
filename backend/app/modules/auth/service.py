"""Auth business logic (plan Section 5A)."""
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.exceptions import UnauthorizedError
from app.core.models import User
from app.core.security import create_access_token, verify_password
from app.modules.auth.schemas import TokenResponse, UserOut


def authenticate(db: Session, username: str, password: str) -> User | None:
    user = db.scalar(select(User).where(User.username == username))
    if user is None or not verify_password(password, user.password_hash):
        return None
    return user


def login(db: Session, username: str, password: str) -> TokenResponse:
    user = authenticate(db, username, password)
    if user is None:
        raise UnauthorizedError("Incorrect username or password")
    return TokenResponse(access_token=create_access_token(user), user=UserOut.model_validate(user))
