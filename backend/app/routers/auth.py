from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import get_settings
from app.db import get_db
from app.models import User
from app.schemas import LoginIn, RegisterIn, TokenOut, UserOut
from app.security import (
    clear_session_cookie,
    create_token,
    current_user,
    hash_password,
    set_session_cookie,
    verify_password,
)
from app.services.ratelimit import FailureLimiter

router = APIRouter(prefix="/api/auth", tags=["auth"])
_s = get_settings()
login_limiter = FailureLimiter(max_failures=_s.login_max_failures, window_s=_s.login_window_s)


def _session(response: Response, u: User) -> TokenOut:
    """Start a browser session (httpOnly cookie) and return the token for API clients."""
    token = create_token(u)
    set_session_cookie(response, token)
    return TokenOut(access_token=token, user=UserOut.model_validate(u))


@router.post("/register", response_model=TokenOut, status_code=201)
def register(body: RegisterIn, response: Response, db: Session = Depends(get_db)):
    if db.scalar(select(User).where(User.email == body.email.lower())):
        raise HTTPException(status.HTTP_409_CONFLICT, "An account with this email already exists")
    u = User(
        name=body.name,
        email=body.email.lower(),
        password_hash=hash_password(body.password),
        role="patient",
        age=body.age,
        city=body.city,
    )
    db.add(u)
    db.commit()
    db.refresh(u)
    return _session(response, u)


@router.post("/login", response_model=TokenOut)
def login(body: LoginIn, request: Request, response: Response, db: Session = Depends(get_db)):
    email = body.email.lower()
    ip = request.client.host if request.client else "unknown"
    wait = login_limiter.retry_after(ip, email)
    if wait is not None:
        raise HTTPException(
            status.HTTP_429_TOO_MANY_REQUESTS,
            "Too many failed sign-in attempts. Try again later.",
            headers={"Retry-After": str(wait)},
        )
    u = db.scalar(select(User).where(User.email == email))
    if not u or not verify_password(body.password, u.password_hash):
        login_limiter.fail(ip, email)
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Incorrect email or password")
    login_limiter.succeed(ip, email)
    if not u.active:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Account disabled")
    return _session(response, u)


@router.post("/logout", status_code=204)
def logout(response: Response):
    """End the browser session. (A bearer token stays valid until it expires.)"""
    clear_session_cookie(response)


@router.get("/me", response_model=UserOut)
def me(user: User = Depends(current_user)):
    return user
