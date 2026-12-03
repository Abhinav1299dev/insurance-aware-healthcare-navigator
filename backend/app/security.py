"""Password hashing (bcrypt), JWT access tokens and role-based access control."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

import bcrypt
import jwt
from fastapi import Depends, HTTPException, Request, Response, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.config import get_settings
from app.db import get_db
from app.models import User

ROLES = ("patient", "staff", "insurer", "admin")
_bearer = HTTPBearer(auto_error=False)


def hash_password(pw: str) -> str:
    return bcrypt.hashpw(pw.encode(), bcrypt.gensalt(rounds=12)).decode()


def verify_password(pw: str, hashed: str) -> bool:
    try:
        return bcrypt.checkpw(pw.encode(), hashed.encode())
    except ValueError:
        return False


def create_token(user: User) -> str:
    s = get_settings()
    now = datetime.now(UTC)
    payload = {
        "sub": str(user.id),
        "email": user.email,
        "role": user.role,
        "iat": now,
        "exp": now + timedelta(minutes=s.jwt_minutes),
    }
    return jwt.encode(payload, s.jwt_secret, algorithm="HS256")


def decode_token(token: str) -> dict:
    return jwt.decode(token, get_settings().jwt_secret, algorithms=["HS256"])


# Browser sessions: the token travels in an httpOnly cookie that page scripts cannot
# read, so an XSS bug cannot steal it. API clients may still send `Authorization: Bearer`.
SESSION_COOKIE = "nav_session"
# CSRF defence for cookie sessions: unsafe requests must carry this header. Browsers
# only let cross-site pages set custom headers after a CORS preflight, which CORS
# grants only to the configured origins. (The cookie is also SameSite=Strict.)
CSRF_HEADER = "X-Requested-With"
CSRF_VALUE = "navigator"
SAFE_METHODS = ("GET", "HEAD", "OPTIONS")


def set_session_cookie(response: Response, token: str) -> None:
    s = get_settings()
    response.set_cookie(
        SESSION_COOKIE,
        token,
        max_age=s.jwt_minutes * 60,
        httponly=True,
        secure=not s.is_development,
        samesite="strict",
        path="/api",
    )


def clear_session_cookie(response: Response) -> None:
    s = get_settings()
    response.delete_cookie(SESSION_COOKIE, path="/api", httponly=True, secure=not s.is_development, samesite="strict")


def request_token(request: Request) -> tuple[str | None, str]:
    """(token, source): the Authorization header wins over the session cookie."""
    auth = request.headers.get("authorization", "")
    if auth.lower().startswith("bearer "):
        return auth[7:].strip(), "header"
    cookie = request.cookies.get(SESSION_COOKIE)
    return (cookie, "cookie") if cookie else (None, "")


def current_user(
    request: Request,
    _bearer_doc: HTTPAuthorizationCredentials | None = Depends(_bearer),  # keeps "Authorize" in /docs
    db: Session = Depends(get_db),
) -> User:
    token, source = request_token(request)
    if token is None:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Not authenticated")
    if source == "cookie" and request.method not in SAFE_METHODS and request.headers.get(CSRF_HEADER) != CSRF_VALUE:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Missing CSRF header")
    try:
        data = decode_token(token)
    except jwt.PyJWTError:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Invalid or expired token") from None
    user = db.get(User, int(data["sub"]))
    if not user or not user.active:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "User not found or disabled")
    request.state.user = user
    return user


def require_role(*roles: str):
    def dep(user: User = Depends(current_user)) -> User:
        if user.role not in roles:
            raise HTTPException(status.HTTP_403_FORBIDDEN, f"Requires role: {', '.join(roles)}")
        return user

    return dep
