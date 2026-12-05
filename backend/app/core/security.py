"""Passwords, session tokens, the signed-in user dependency, CSRF origin check and a sign-in
rate limiter.

Sessions are opaque random tokens sent as an HttpOnly cookie (browsers) or
"Authorization: Bearer <token>" (mobile, scripts). The database stores only their SHA-256, so
sessions can be listed and revoked and a database leak does not leak usable tokens."""

import hashlib
import secrets
import time
from collections import defaultdict, deque
from datetime import datetime, timedelta, timezone
from typing import Annotated

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError
from fastapi import Depends, Request, Response, status
from fastapi.responses import JSONResponse
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import AppError, ForbiddenError, UnauthorizedError
from app.core.settings import settings
from app.db.depend import db_connection
from app.logger.logger import logger
from app.models.auth.user_model import User, UserSession

_hasher = PasswordHasher()  # argon2id
# Verified against when the email does not exist, so both cases take the same time.
_DUMMY_HASH = _hasher.hash(secrets.token_urlsafe(16))
UNSAFE_METHODS = frozenset({"POST", "PUT", "PATCH", "DELETE"})
_SEEN_REFRESH = timedelta(minutes=5)  # write last_seen_at at most this often


def hash_password(password: str) -> str:
    return _hasher.hash(password)


def verify_password(password: str, password_hash: str | None) -> bool:
    try:
        return _hasher.verify(password_hash or _DUMMY_HASH, password) and password_hash is not None
    except (VerificationError, InvalidHashError):
        return False


def hash_token(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def new_session_token() -> tuple[str, str]:
    """(token for the client, hash to store)."""
    token = secrets.token_urlsafe(32)
    return token, hash_token(token)


def session_expiry() -> datetime:
    return datetime.now(timezone.utc) + timedelta(hours=settings.SESSION_TTL_HOURS)


def set_session_cookie(response: Response, token: str) -> None:
    response.set_cookie(
        key=settings.SESSION_COOKIE_NAME,
        value=token,
        max_age=settings.SESSION_TTL_HOURS * 3600,
        httponly=True,
        secure=settings.SESSION_COOKIE_SECURE,
        samesite=settings.SESSION_COOKIE_SAMESITE,
        path="/",
    )


def clear_session_cookie(response: Response) -> None:
    response.delete_cookie(settings.SESSION_COOKIE_NAME, path="/", secure=settings.SESSION_COOKIE_SECURE, httponly=True, samesite=settings.SESSION_COOKIE_SAMESITE)


def aware(value: datetime) -> datetime:
    # SQLite returns naive datetimes; they are UTC.
    return value if value.tzinfo else value.replace(tzinfo=timezone.utc)


def bearer_token(request: Request) -> str | None:
    scheme, _, token = (request.headers.get("authorization") or "").partition(" ")
    return token.strip() if scheme.lower() == "bearer" and token.strip() else None


async def session_for_token(session: AsyncSession, token: str | None) -> tuple[UserSession, User] | None:
    if not token or len(token) > 200:
        return None
    row = (await session.execute(select(UserSession, User).join(User, User.id == UserSession.user_id).where(UserSession.token_hash == hash_token(token)))).first()
    if row is None:
        return None
    user_session, user = row
    now = datetime.now(timezone.utc)
    if user_session.revoked_at is not None or aware(user_session.expires_at) <= now or not user.is_active:
        return None
    if user_session.last_seen_at is None or now - aware(user_session.last_seen_at) > _SEEN_REFRESH:
        user_session.last_seen_at = now
        await session.commit()
    return user_session, user


async def get_current_session(request: Request, session: AsyncSession = Depends(db_connection)) -> tuple[UserSession, User]:
    found = await session_for_token(session, request.cookies.get(settings.SESSION_COOKIE_NAME) or bearer_token(request))
    if found is None:
        raise UnauthorizedError()
    return found


async def get_current_user(current: tuple[UserSession, User] = Depends(get_current_session)) -> User:
    return current[1]


async def get_admin_user(user: User = Depends(get_current_user)) -> User:
    if user.role != "admin":
        raise ForbiddenError("admin_required", "This needs an administrator account")
    return user


CurrentSession = Annotated[tuple[UserSession, User], Depends(get_current_session)]
CurrentUser = Annotated[User, Depends(get_current_user)]
AdminUser = Annotated[User, Depends(get_admin_user)]


async def require_trusted_origin(request: Request, call_next):
    """CSRF guard for cookie auth: browsers always send Origin on cross-origin writes, so a foreign
    Origin is rejected. Requests without Origin (curl, servers) carry no browser cookie risk."""
    origin = request.headers.get("origin")
    if request.method in UNSAFE_METHODS and origin and origin not in settings.CORS_ORIGINS:
        logger.warning("Rejected %s %s from untrusted origin", request.method, request.url.path)
        return JSONResponse(status_code=status.HTTP_403_FORBIDDEN, content={"detail": {"code": "untrusted_origin", "message": "Request origin is not allowed"}})
    return await call_next(request)


class SlidingWindowLimiter:
    # shortcut: in-process memory, so each worker counts separately; move to Redis when running several workers.
    def __init__(self, attempts: int, window_seconds: int):
        self.attempts = attempts
        self.window = window_seconds
        self._hits: dict[str, deque[float]] = defaultdict(deque)

    def check(self, key: str) -> None:
        now = time.monotonic()
        hits = self._hits[key]
        while hits and now - hits[0] > self.window:
            hits.popleft()
        if len(hits) >= self.attempts:
            raise AppError("too_many_attempts", "Too many attempts. Wait a few minutes and try again.", status.HTTP_429_TOO_MANY_REQUESTS)
        hits.append(now)

    def reset(self) -> None:
        self._hits.clear()


login_limiter = SlidingWindowLimiter(settings.LOGIN_ATTEMPTS_PER_WINDOW, settings.LOGIN_WINDOW_SECONDS)


def client_key(request: Request, email: str = "") -> str:
    host = request.client.host if request.client else "unknown"
    return f"{host}|{email.lower()}"
