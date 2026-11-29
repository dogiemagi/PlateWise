from datetime import datetime, timedelta, timezone

import bcrypt
import jwt
from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from . import settings
from .db import get_db
from .models import User

SECRET = settings.JWT_SECRET
ALGO = "HS256"
TOKEN_DAYS = 14
bearer = HTTPBearer(auto_error=False)


def hash_password(pw: str) -> str:
    return bcrypt.hashpw(pw.encode()[:72], bcrypt.gensalt()).decode()


# Verified when the email is unknown, so "no such user" costs the same time as "wrong password"
# (otherwise response time reveals which emails are registered).
_DUMMY_HASH = hash_password("timing-equaliser")


def verify_password(pw: str, hashed: str | None) -> bool:
    try:
        ok = bcrypt.checkpw(pw.encode()[:72], (hashed or _DUMMY_HASH).encode())
    except ValueError:
        return False
    return ok and hashed is not None


def make_token(user_id: int, days: float = TOKEN_DAYS) -> str:
    now = datetime.now(timezone.utc)
    return jwt.encode({"sub": str(user_id), "iat": now, "exp": now + timedelta(days=days)}, SECRET, algorithm=ALGO)


def current_user(cred: HTTPAuthorizationCredentials | None = Depends(bearer), db: Session = Depends(get_db)) -> User:
    if not cred:
        raise HTTPException(401, "Not authenticated")
    try:
        uid = int(jwt.decode(cred.credentials, SECRET, algorithms=[ALGO])["sub"])
    except (jwt.PyJWTError, KeyError, ValueError):
        raise HTTPException(401, "Invalid or expired token")
    user = db.get(User, uid)
    if not user:
        raise HTTPException(401, "User not found")
    return user
