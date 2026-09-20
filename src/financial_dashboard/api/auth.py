"""One shared family password -> a signed session cookie. Deliberately small.

With FAMILY_PASSWORD unset the API is open (local development). Set it before the site is
reachable from outside the house.
"""

import hashlib
import hmac
import time
from collections import defaultdict, deque
from datetime import UTC, datetime, timedelta

import jwt
from fastapi import APIRouter, HTTPException, Request, Response
from pydantic import BaseModel

from financial_dashboard.core.settings import settings

COOKIE = "fd_session"
ALGORITHM = "HS256"
MAX_FAILURES = 8
WINDOW_SECONDS = 600

router = APIRouter(prefix="/api", tags=["auth"])
_failures: dict[str, deque[float]] = defaultdict(deque)


def auth_required() -> bool:
    return bool(settings.family_password.strip())


def _secret() -> str:
    """Always a 64-character key, whatever was configured, so a short JWT_SECRET is not a weak one.

    An explicit JWT_SECRET is preferred; without one the key derives from the family password,
    which also means changing the password signs everybody out.
    """
    material = settings.jwt_secret.strip() or settings.family_password
    return hashlib.sha256(f"financial-dashboard:{material}".encode()).hexdigest()


def make_token(now: datetime | None = None) -> str:
    now = now or datetime.now(UTC)
    payload = {"sub": "family", "iat": now, "exp": now + timedelta(days=settings.session_days)}
    return jwt.encode(payload, _secret(), algorithm=ALGORITHM)


def token_valid(token: str | None) -> bool:
    if not token:
        return False
    try:
        jwt.decode(token, _secret(), algorithms=[ALGORITHM])
        return True
    except jwt.PyJWTError:
        return False


def require_user(request: Request) -> None:
    """Dependency for every data route."""
    if auth_required() and not token_valid(request.cookies.get(COOKIE)):
        raise HTTPException(status_code=401, detail="login required")


def _too_many(ip: str) -> bool:
    q, now = _failures[ip], time.monotonic()
    while q and now - q[0] > WINDOW_SECONDS:
        q.popleft()
    return len(q) >= MAX_FAILURES


class LoginBody(BaseModel):
    password: str


@router.post("/login")
def login(body: LoginBody, request: Request, response: Response) -> dict:
    ip = request.client.host if request.client else "?"
    if _too_many(ip):
        raise HTTPException(status_code=429, detail="too many attempts, wait ten minutes")
    if not auth_required():
        return {"ok": True, "auth_required": False}
    if not hmac.compare_digest(body.password.encode(), settings.family_password.encode()):
        _failures[ip].append(time.monotonic())
        raise HTTPException(status_code=401, detail="wrong password")
    response.set_cookie(
        COOKIE,
        make_token(),
        max_age=settings.session_days * 86400,
        httponly=True,
        samesite="lax",
        secure=request.url.scheme == "https" or request.headers.get("x-forwarded-proto") == "https",
        path="/",
    )
    return {"ok": True, "auth_required": True}


@router.post("/logout")
def logout(response: Response) -> dict:
    response.delete_cookie(COOKIE, path="/")
    return {"ok": True}


@router.get("/me")
def me(request: Request) -> dict:
    required = auth_required()
    return {
        "auth_required": required,
        "authenticated": (not required) or token_valid(request.cookies.get(COOKIE)),
    }
